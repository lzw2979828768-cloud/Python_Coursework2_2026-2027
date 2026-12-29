"""Choose V1/V2 Byte-mode plans from the shared, reviewed specification.

Auto uses the lowest fitting ECC (L, M, Q, H), then the smallest version.
Locked parameters are never changed. Empty-text policy belongs to QRService;
zero bytes are valid here for capacity queries. No GUI or encoding side effects.
"""

from importlib.resources import files
import json

from ..errors import ErrorCode, QRGenerationError
from ..models import BlockGroup, ECCLevel, EncodingPlan


_ECC_ORDER = ("L", "M", "Q", "H")


def _load_plans() -> tuple[EncodingPlan, ...]:
    """Reject broken resources as configuration errors, not capacity failures."""
    resource = files("qr_app.resources").joinpath("qr_capacity_v1_v2.json")
    table = json.loads(resource.read_text(encoding="utf-8"))
    if table["schema_version"] != "1.0":
        raise ValueError("Unsupported capacity specification schema")
    plans = []
    for entry in table["plans"]:
        fields = dict(entry)
        fields["ecc_level"] = ECCLevel(fields["ecc_level"])
        fields["block_groups"] = tuple(BlockGroup(**g) for g in fields["block_groups"])
        plans.append(EncodingPlan(**fields))
    expected = {(version, ecc) for version in (1, 2) for ecc in _ECC_ORDER}
    if len(plans) != 8 or {(p.version, p.ecc_level) for p in plans} != expected:
        raise ValueError("Specification must contain each V1/V2 ECC combination exactly once")
    return tuple(sorted(plans, key=lambda p: (_ECC_ORDER.index(p.ecc_level), p.version)))


def get_candidate_plans(
    version: int | str = "auto", ecc_level: str = "auto", mode: str = "extended",
) -> tuple[EncodingPlan, ...]:
    """Return immutable plans allowed by the controls, in selection order.

    This is also the capacity-query API: a locked pair yields one plan; Auto
    yields the allowed candidates. It does not generate a QR or consume text.
    """
    valid_version = ((type(version) is int and version in (1, 2))
                     or (isinstance(version, str) and version == "auto"))
    if (not valid_version
            or not isinstance(ecc_level, str) or ecc_level not in (*_ECC_ORDER, "auto")
            or not isinstance(mode, str) or mode not in ("baseline", "extended")):
        raise QRGenerationError(ErrorCode.INVALID_OPTION, "The version, error correction level or mode is invalid.")
    if mode == "baseline" and (version, ecc_level) != (1, "L"):
        raise QRGenerationError(
            ErrorCode.MODE_PARAMETER_CONFLICT, "Baseline mode requires Version 1 and Level L.",
        )
    return tuple(p for p in _load_plans()
                 if (version == "auto" or p.version == version)
                 and (ecc_level == "auto" or p.ecc_level == ecc_level))


def select_version(
    byte_length: int, version: int | str, ecc_level: str, mode: str,
) -> EncodingPlan:
    """Implement QRService.VersionSelector; raise safe business errors.

    Capacity errors report the largest capacity permitted by the locked
    controls. Resource corruption deliberately propagates to the service's
    internal-error boundary instead of being mistaken for user input errors.
    """
    if type(byte_length) is not int or byte_length < 0:
        raise QRGenerationError(ErrorCode.INVALID_OPTION, "The input byte length must be a non-negative integer.")
    candidates = get_candidate_plans(version, ecc_level, mode)
    for plan in candidates:
        if byte_length <= plan.capacity_bytes:
            return plan
    capacity = max(p.capacity_bytes for p in candidates)
    raise QRGenerationError(
        ErrorCode.CAPACITY_EXCEEDED,
        f"The input is {byte_length} bytes. The selected version and error correction level allow "
        f"at most {capacity} bytes. Shorten the text or change version/ECC.",
        {"byte_length": byte_length, "capacity_bytes": capacity},
    )
