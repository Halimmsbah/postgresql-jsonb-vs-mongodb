"""Check the output of d3_builder_explain.py: every EXPLAIN block must use its expected index
and contain no Seq Scan.   python docs/experiments/D3/check_builder_explain_output.py OUTPUT.txt
Exit code 0 only if all blocks pass."""
import re
import sys

text = open(sys.argv[1]).read()
blocks = re.split(r"^##### ", text, flags=re.M)[1:]
failed = 0
for block in blocks:
    head, body = block.split("\n", 1)
    body = body.split("#####")[0]
    expected = re.search(r"expected_index=(\S+)", head).group(1)
    used = re.findall(r"(?:Index Scan using|Bitmap Index Scan on|Index Only Scan using) (\S+)", body)
    ok = expected in used and "Seq Scan" not in body
    failed += not ok
    print("OK  " if ok else "FAIL", head, "->", used or "no index (Seq Scan)")
print(f"{len(blocks) - failed}/{len(blocks)} plans used the expected index")
sys.exit(1 if failed or not blocks else 0)
