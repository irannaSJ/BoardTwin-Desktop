def apply_calibration(adc: int, cal: dict) -> float:
    """Apply calibration formula defined in the board JSON profile."""
    cal_type = cal.get("type", "linear")

    if cal_type == "linear_anchor":
        anchor_y = float(cal.get("anchor_y", 0.0))
        anchor_adc = float(cal.get("anchor_adc", 0.0))
        slope = float(cal.get("slope", 1.0))
        return anchor_y + (adc - anchor_adc) * slope

    # Default: linear (y = offset + adc * slope)
    offset = float(cal.get("offset", 0.0))
    slope = float(cal.get("slope", 1.0))
    return offset + adc * slope


def eval_channel(info: dict, adc: int, bank: dict, tolerance_c: float, open_adc: int) -> dict:
    cal = bank.get("calibration", {})
    targets = bank.get("targets", [])
    unit = bank.get("unit", "°C")

    value = apply_calibration(adc, cal)

    if adc >= open_adc - 5:
        status = "OPEN"
        detail = f"Unconnected / open circuit (0x{open_adc:04X})"
        nearest = None
        delta = None
    elif targets:
        nearest = min(targets, key=lambda t: abs(t - value))
        delta = value - nearest
        if abs(delta) <= tolerance_c:
            status = "PASS"
            detail = f"Within ±{tolerance_c:.1f}{unit} of {nearest:+.1f}{unit}"
        else:
            status = "FAIL"
            detail = f"Off by {delta:+.1f}{unit} from {nearest:+.1f}{unit}"
    else:
        status = "PASS"
        detail = "No target configured"
        nearest = None
        delta = None

    return {
        "ch": info.get("ch", "CH"),
        "pin": info.get("pin", ""),
        "opamp": info.get("opamp", ""),
        "adc_pin": info.get("adc", ""),
        "probe": info.get("probe", ""),
        "adc": adc,
        "hex": f"0x{adc:04X}",
        "temp_c": round(value, 2),
        "unit": unit,
        "status": status,
        "detail": detail,
        "nearest": nearest,
        "delta": round(delta, 2) if delta is not None else None,
    }