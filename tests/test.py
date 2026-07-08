from bgp_monitor import parse_bgp_summary, has_best_path, ping_failed

def test_parse_bgp_summary_up():
    output = """
BGP router identifier 1.1.1.1, local AS number 100
Neighbor        V    AS  MsgRcvd  MsgSent  TblVer  InQ  OutQ  Up/Down   State/PfxRcd
10.0.0.2        4   100       10       10       5    0     0   00:05:00  5
"""
    result = parse_bgp_summary(output)
    assert len(result) == 1
    assert result[0]["neighbor"] == "10.0.0.2"
    assert result[0]["state_or_pfxrcd"] == "5"
    assert result[0]["state_or_pfxrcd"].isdigit() is True

def test_parse_bgp_summary_down():
    output = """
BGP router identifier 1.1.1.1, local AS number 100
Neighbor        V    AS  MsgRcvd  MsgSent  TblVer  InQ  OutQ  Up/Down   State/PfxRcd
10.0.0.10       4   200        8        8       5    0     0   00:03:00  Active
"""
    result = parse_bgp_summary(output)
    assert result[0]["state_or_pfxrcd"] == "Active"
    assert result[0]["state_or_pfxrcd"].isdigit() is False

def test_has_best_path_true():
    assert has_best_path("*> 3.3.3.3/32  10.0.0.10") is True

def test_has_best_path_false():
    assert has_best_path("* 3.3.3.3/32  10.0.0.10") is False

def test_ping_failed_zero():
    assert ping_failed("Success rate is 0 percent") is True

def test_ping_failed_success():
    assert ping_failed("!!!!!  Success rate is 100 percent") is False
