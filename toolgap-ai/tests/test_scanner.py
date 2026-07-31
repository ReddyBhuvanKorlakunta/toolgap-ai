from toolgap_ai.security.scanner import SecurityScanner


def test_scanner_flags_dangerous_code():
    scanner = SecurityScanner()

    findings = scanner.scan("import os\nos.system('rm -rf /')")
    assert any("os" in f for f in findings)

    findings = scanner.scan("eval('1+1')")
    assert any("eval" in f for f in findings)

    findings = scanner.scan("open('/etc/passwd').read()")
    assert any("open" in f for f in findings)


def test_scanner_allows_safe_code():
    scanner = SecurityScanner()
    safe_code = '''
def date_difference(start_date: str, end_date: str) -> int:
    from datetime import date
    y1, m1, d1 = (int(p) for p in start_date.split("-"))
    y2, m2, d2 = (int(p) for p in end_date.split("-"))
    return abs((date(y2, m2, d2) - date(y1, m1, d1)).days)
'''
    assert scanner.scan(safe_code) == []
