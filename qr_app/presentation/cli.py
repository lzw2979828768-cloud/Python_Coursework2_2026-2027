"""CLI adapter: one accepted input, one service call, optional extensions/export."""

import argparse
import sys

from ..errors import ArtifactSaveError, ErrorCode, QRContractError
from ..models import QRRequest, Source
from ..service import QRService
from ..extensions.mask_selector import select_mask
from ..extensions.version_selector import select_version
from .trace_export import quoted, render_report, render_summary, save_report


class _Parser(argparse.ArgumentParser):
    def __init__(self, output, error):
        super().__init__(prog="main_cli.py", allow_abbrev=False,
            description="Generate V1/V2, L/M/Q/H QR matrices with eight-mask scoring and strict ISO-8859-1 input.",
            epilog="Omit --text/--stdin to show the input menu. End multiline input with a line containing :end. "
                   "The usage log is not written automatically; step reports contain the original input and reversible encoding data.")
        self._output, self._error = output, error

    def _print_message(self, message, file=None):
        if message:
            (self._output if file is sys.stdout else self._error).write(message)


def _remove_submission_newline(text: str) -> str:
    if text.endswith("\n"):
        text = text[:-1]
        if text.endswith("\r"):
            text = text[:-1]
    return text


def _interactive_input(input_stream, output_stream, error_stream) -> tuple[str | None, int]:
    """Collect one submission; menu choices and terminators are never QR data."""
    while True:
        output_stream.write("Choose an input method:\n1. Single line\n2. Multiple lines\n0. Exit\nEnter option:\n")
        output_stream.flush()
        line = input_stream.readline()
        if line == "":
            error_stream.write("No option received (EOF); no generation request was submitted.\n")
            return None, 2
        choice = _remove_submission_newline(line).strip()
        if choice == "0":
            output_stream.write("Exited.\n")
            return None, 0
        if choice in ("1", "2"):
            break
        error_stream.write("Invalid option; enter 1, 2 or 0.\n")

    if choice == "1":
        output_stream.write("Enter text (single line, press Enter to submit, leading and trailing spaces are kept):\n")
        output_stream.flush()
        line = input_stream.readline()
        if line == "":
            error_stream.write("No text received (EOF); no generation request was submitted.\n")
            return None, 2
        return _remove_submission_newline(line), 0

    output_stream.write("Enter multiple lines; finish with a line containing only :end.\n"
                        "Line breaks and spaces are preserved; the submit Enter is not content, and a blank line before :end keeps a trailing newline.\n")
    output_stream.flush()
    lines = []
    while True:
        line = input_stream.readline()
        if line == "":
            error_stream.write("EOF reached before :end; no generation request was submitted.\n")
            return None, 2
        if _remove_submission_newline(line) == ":end":
            return _remove_submission_newline("".join(lines)), 0
        lines.append(line)


def _run(argv, service, input_stream, output_stream, error_stream):
    parser = _Parser(output_stream, error_stream)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--text", metavar="TEXT", help="Encode the argument text verbatim, including the empty string")
    group.add_argument("--stdin", action="store_true", help="Read all UTF-8 standard input, keeping any trailing newline")
    # E01 integration: December 2026. Omitted flags preserve the legacy path.
    parser.add_argument("--version", choices=["auto", "1", "2"],
                        help="Enable the version extension; auto chooses, 1/2 locks the version")
    parser.add_argument("--ecc", choices=["auto", "L", "M", "Q", "H"],
                        help="Enable the error-correction extension; auto chooses the lowest usable level, L/M/Q/H locks it")
    parser.add_argument("--mask", choices=["auto", *map(str, range(8))],
                        help="Enable full mask selection; auto chooses the lowest penalty, 0..7 selects manually; defaults to auto with version/ECC, otherwise Mask 0")
    parser.add_argument("--show-steps", action="store_true", help="Display the full real step report in the terminal")
    parser.add_argument("--steps-out", metavar="PATH", help="Export a UTF-8 step report; the parent directory must exist")
    parser.add_argument("--overwrite", action="store_true", help="Allow replacing an existing report named by --steps-out")
    try:
        args = parser.parse_args(argv)
        if args.overwrite and args.steps_out is None:
            parser.error("--overwrite must be used with --steps-out")
    except SystemExit as error:
        return int(error.code)

    if args.text is not None:
        text = args.text
    elif args.stdin:
        text = input_stream.read()
    else:
        text, code = _interactive_input(input_stream, output_stream, error_stream)
        if text is None:
            return code

    version_options = args.version is not None or args.ecc is not None
    version = ("auto" if args.version in (None, "auto") else int(args.version)) if version_options else 1
    ecc_level = (args.ecc or "auto") if version_options else "L"
    mask_id = ("auto" if version_options else 0) if args.mask is None else (
        "auto" if args.mask == "auto" else int(args.mask))
    request = QRRequest(text=text, source=Source.CLI,
                        mode="extended" if version_options or args.mask is not None else "baseline",
                        version=version, ecc_level=ecc_level, mask_id=mask_id)
    try:
        result = (QRService(version_selector=select_version, mask_selector=select_mask)
                  if service is None else service).generate_qr(request)
    except QRContractError:
        error_stream.write("INVALID_REQUEST: The CLI request violates the shared contract; please contact the maintainer.\n")
        return 4
    except Exception:
        error_stream.write("INTERNAL_GENERATION_ERROR: The generation service failed internally.\n")
        return 4

    code = 0 if result.generation_success else (
        4 if result.error_code == ErrorCode.INTERNAL_GENERATION_ERROR else 1)
    if not result.generation_success:
        error_stream.write(f"{result.error_code}: {result.error_message}\n")
    # Render once and reuse for display/export; never request a new generation.
    report = render_report(request, result) if args.show_steps or args.steps_out is not None else None
    output_stream.write(report if args.show_steps else render_summary(request, result))
    output_stream.flush()
    if args.steps_out is not None:
        try:
            saved = save_report(report, args.steps_out, overwrite=args.overwrite)
        except ArtifactSaveError as error:
            error_stream.write(f"{error.code}: {error.message} QR generation state is unchanged.\n")
            return 3
        output_stream.write(f"Step report saved (JSON path): {quoted(str(saved))}\n")
    return code


def main(argv=None, *, service=None, input_stream=None, output_stream=None, error_stream=None) -> int:
    """Return an exit code; injected streams remain owned by the caller."""
    input_stream = sys.stdin if input_stream is None else input_stream
    output_stream = sys.stdout if output_stream is None else output_stream
    error_stream = sys.stderr if error_stream is None else error_stream
    try:
        return _run(argv, service, input_stream, output_stream, error_stream)
    except KeyboardInterrupt:
        error_stream.write("Operation interrupted.\n")
        return 130
    except (OSError, UnicodeError):
        error_stream.write("CLI_IO_ERROR: Input or output failed; standard input must be UTF-8.\n")
        return 3
    except Exception:
        error_stream.write("CLI_INTERNAL_ERROR: Result display or export preparation failed; please contact the maintainer.\n")
        return 4


def configure_stdio() -> None:
    """Only the executable entry point reconfigures process streams."""
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict",
                               newline="" if stream is sys.stdin else "\n")
