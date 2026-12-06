# Reviewed complete notices that go-mod-update-modules labels Unknown.
# Match their checked bytes, preserving generated metadata and compound notices.
python __anonymous() {
    import re

    reviewed = {
        "6be4dff96499e563e8b776f92bf18876": ("ISC",),
        "1269f40c0d099c21a871163984590d89": ("Apache-2.0",),
        "04424bc6f5a5be60691b9824d65c2ad8": ("Apache-2.0",),
        "8bae8b116e2cfd723492b02d9a212fe2": ("BSD-3-Clause",),
        "51a155ca01d48efcd9a4acb2b07555cc": ("BSD-3-Clause",),
        "c510a2a01572b82d27f28fd4d02ca318": ("BSD-3-Clause",),
        "2d6fc0e85c3f118af64c85a78d56d3cf": ("Apache-2.0",),
        "27ef03aa2da6e424307f102e8b42621d": ("Apache-2.0",),
        "4c728948788b1a02f33ae4e906546eef": ("BSD-3-Clause",),
        "2ade771c7d7211af507864e8dd520529": ("Apache-2.0",),
        "24dad3abbe7a8f390afc8ab967bfefa7": ("Apache-2.0", "BSD-3-Clause"),
        "fbbaf7613c100c84b8f20701859dee2d": ("Apache-2.0", "MIT"),
        "259f3802525423b1a33efb1b85f64e18": ("BSD-3-Clause",),
        "4a1cd241543bc24ca646216d5070e3ba": ("BSD-2-Clause",),
        "f9a9166bea9f7824860e08378d6ca5e3": ("BSD-3-Clause",),
        "b8b79c7d4cda128290b98c6a21f9aac6": ("BSD-3-Clause",),
        "591778525c869cdde0ab5a1bf283cd81": ("BSD-3-Clause",),
        "2ba6b7bd91e16af46a856eca87db2504": ("BSD-3-Clause",),
        "1e8b7dc8b906737639131047a590f21d": ("BSD-3-Clause",),
        "3c82255323cf3d48815acdbf9068b715": ("BSD-3-Clause",),
        "68f2948d3c4943313d07e084a362486c": ("BSD-3-Clause",),
        "b32b347fe7ed4541e05033e8b0b29001": ("BSD-3-Clause",),
        "ecf8a8a60560c35a862a4a545f2db1b3": ("BSD-2-Clause",),
        "ea3cf2b58bb56d2b1c68210aa3e4eb3b": ("MIT",),
        "97cfbd22a0fc0cff1fe2f53dac5c47aa": ("MPL-2.0",),
        "c30eee78985cf2584cded5f89ba3d787": ("BSD-3-Clause",),
        "390892c6562af0d807e527b06d635f94": ("MIT",),
        "a4f18d2ec15b4dc2a36444900c5b98ab": ("BSD-3-Clause",),
        "920d76114a32b0fb75b3f2718c5a91be": ("Apache-2.0",),
        "bae61b1c684545e541d5266ffdb7af87": ("BSD-3-Clause",),
        "545d3f23616dee7495323aeb0b098df3": ("Apache-2.0", "BSD-3-Clause"),
        "6eb8be47a6e20b65c54e10079cf78fed": ("BSD-2-Clause",),
    }
    references = []
    licenses = set()
    for reference in (d.getVar("LIC_FILES_CHKSUM") or "").split():
        if ";spdx=Unknown" in reference:
            checksum = re.search(r";md5=([0-9a-f]{32})(?:;|$)", reference)
            identifiers = reviewed.get(checksum.group(1)) if checksum else None
            if not identifiers:
                bb.fatal("Review the unclassified module license: %s" % reference)
            licenses.update(identifiers)
            replacement = ";spdx=" + identifiers[0] if len(identifiers) == 1 else ""
            reference = reference.replace(";spdx=Unknown", replacement)
        references.append(reference)
    d.setVar("LIC_FILES_CHKSUM", " ".join(references))
    if licenses:
        expression = "(" + " & ".join(sorted(licenses)) + ")"
        d.setVar("LICENSE", re.sub(r"\bUnknown\b", expression, d.getVar("LICENSE")))
}
