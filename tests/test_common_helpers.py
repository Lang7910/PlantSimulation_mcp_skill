from ps_mcp.tools.common import fail, ok, result


def test_result_wraps_success_payload_under_data():
    assert result({"value": 1}) == {"success": True, "data": {"value": 1}}


def test_result_wraps_errors_consistently():
    assert result(error="bad input", code="invalid") == {
        "success": False,
        "error": "bad input",
        "code": "invalid",
    }


def test_existing_ok_fail_shape_is_preserved():
    assert ok(value=1) == {"success": True, "value": 1}
    assert fail("bad input", code="invalid") == {
        "success": False,
        "error": "bad input",
        "code": "invalid",
    }
