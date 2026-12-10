"""Build every stage. Prints the SHA-256 of each CTFd bundle. Stage 6 has no
bundle: it writes the Redemption box's certificate and the judge's flag."""
import stage1, stage2, stage3, stage4, stage5, stage6

for mod in (stage1, stage2, stage3, stage4, stage5, stage6):
    out, h, _ = mod.build()
    print(f"{out.split('/')[-1]}  {h or '(container files)'}")
