"""The language packs of OCR, pinned: one fixed commit of the official tessdata_fast repository, and for each file its
exact size and its git object id (SHA-1 of "blob <size>\0" + the bytes, as listed by the repository's tree at that
commit). A download is used only when it matches both. SHA256 holds the SHA-256 of a pack once it has been measured;
when it is there it is checked too. Both are checked after the download and again before every use
(ocr_languages.downloaded).
Still open: the SHA-256 of the 33 packs that are only downloaded (about 93 MB together). tools/ocr_pack_sha256.py
measures them from the pinned commit (only files that match size and git object id) and prints the lines for SHA256."""
import hashlib
from typing import Dict, Tuple

COMMIT = "87416418657359cb625c412a48b6e1d6d41c29bd"   # tessdata_fast, 1 Aug 2024 (the newest at the time of pinning)
URL = "https://github.com/tesseract-ocr/tessdata_fast/raw/" + COMMIT + "/{code}.traineddata"

PINS: Dict[str, Tuple[int, str]] = {
    "sqi": (1874705, "9624fbf33452a95dd5a0a3a93fe9876108104895"),
    "bul": (1675212, "1e65588d127d918ef3ba95b785b446f15827d60f"),
    "cat": (1146012, "3fcd350dd2bb76503de90249111fff4e3c6aa0f0"),
    "hrv": (4103348, "6dd4f8638a58eb0663e8f9a80a355c505dcf01a6"),
    "ces": (3795684, "dd6fc79a62f9fcd1c7c6da06b31bb4fdb10dc173"),
    "dan": (2580059, "85501b582937493f9ae6a64ccd0a6bb0a2ea33d5"),
    "nld": (6050296, "53ce95a9c2488a9a0228939944a184157373d0ae"),
    "est": (4458101, "a2b52c3388358e6dfc4eb8d64d8fc6afbb3630ea"),
    "fin": (7865732, "73f92402f1891b9066e0e145f245145a2402105c"),
    "ell": (1419514, "ed98ae1a88d84414da316e6eeab3232f2c68639b"),
    "heb": (961404, "7356caf3cddc9c867fe6727e17726727b8284608"),
    "hun": (5296273, "5d24fa8e922d6b57853dcb0cc490060c76643cab"),
    "lav": (2717247, "71d925c8b6c73980157fd0128412b46e6e8396b5"),
    "lit": (3154896, "af9e2b3cd6a65650206b7d89f1b93b51683b9692"),
    "msa": (1747801, "f0e2b8bef0a681f09baac99a418529205ee80201"),
    "nor": (3610079, "9209df2c9904c127437c07e16c287cdefd024e7c"),
    "pol": (4765518, "2382f568f0ce0c4c0a7f4380a291255514e5e97f"),
    "ron": (2376323, "04cd2bc7b471431354e9446e973f3472f442e189"),
    "srp": (2149931, "530fb4b1cb27f369bbee7eb0add89bfd73d6f15c"),
    "slk": (4427661, "ca99e3e82f69a0e16b48cdfec3c4e706758269f2"),
    "slv": (3003829, "835954e891897d3c8b63db48cb5c2712ef2e6b11"),
    "swe": (4167034, "684e1fa66e4a55b983febf5f9ed04f26ad946e59"),
    "ukr": (3825102, "d02cf90b2911a3da66dac6ae380bcefb18dd7663"),
    "chi_tra": (2366642, "1955cd8b8d076b898616e9c2c1ace65b43105356"),
    "hin": (1122751, "a8f0aaec09378115b12a2c6287c57695d082aea2"),
    "ben": (855841, "7e9054d1de309714009a85555f5276168d41af9c"),
    "por": (1982756, "e9f373e95c66b4bf557c263721ef31f78e5bc301"),
    "ind": (1122661, "3013f50cd2af9aceca00e865ed889144865f0848"),
    "urd": (1398718, "715a159d4abea25294c82971be28be215b3d1c4a"),
    "rus": (3861738, "b146cb2263acbc6383f8e92ea0ce759537687bb8"),
    "vie": (531275, "e54a5912fb634c581c4a45ae9f37cbc021ec7140"),
    "kor": (1677415, "60986d44497689f3abace0b148199476d93292e1"),
    "tha": (1072600, "ea28de3985668cac00d261c5b91f023ea66e19cd"),
    "eng": (4113088, "bbef4675053b5b468cdb477053e28b1c698ba08e"),
    "deu": (1525436, "97ed7b2b60f2771c07040660ef0f6daf596dc7bf"),
    "fra": (1130365, "d9e2b2160be0d1ca3b8f1bf2730fae476ef3b4a6"),
    "spa": (2294433, "72e901f13ca52cfe34cf239a368b9ed3c0ddaf26"),
    "ita": (2701314, "edbffbe0e51892b240630b5eeabededa7e7c9c4f"),
    "tur": (4550554, "1f0b331ef29f50ceb7c44da58e38c7ec42314d0a"),
    "ara": (1432056, "c8d129c67821c1592cac46836686b057ecc203dc"),
    "fas": (431500, "1a17ee02076107e73abd15d2038389150c8f824f"),
    "chi_sim": (2469156, "388bac276d033d06e5ed5ba7a7ad14ae58f97dab"),
    "jpn": (2471260, "c4178f89991bde90b7fdc647e3e1901868423bd0"),
}
# the packs that also come with the program: the same values as packaging/macos/build-tesseract.sh
SHA256: Dict[str, str] = {
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    "deu": "19d219bbb6672c869d20a9636c6816a81eb9a71796cb93ebe0cb1530e2cdb22d",
    "fra": "ced037562e8c80c13122dece28dd477d399af80911a28791a66a63ac1e3445ca",
    "spa": "6f2e04d02774a18f01bed44b1111f2cd7f3ba7ac9dc4373cd3f898a40ea6b464",
    "ita": "b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827",
    "tur": "7393381111e1152420fc4092cb44eef4237580d21b92bf30d7d221aad192c6b7",
    "ara": "e3206d3dc87fd50c24a0fb9f01838615911d25168f4e64415244b67d2bb3e729",
    "fas": "db1c0a91208aff00d3cf1ed2c1d23f76419afd5f024688b4f71adc3f2ce4a505",
    "chi_sim": "a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730",
    "jpn": "1f5de9236d2e85f5fdf4b3c500f2d4926f8d9449f28f5394472d9e8d83b91b4d",
}


def git_object_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def matches(code: str, data: bytes) -> bool:
    """True only for the exact file of that language at the pinned commit."""
    pin = PINS.get(code)
    if pin is None or len(data) != pin[0] or git_object_id(data) != pin[1]:
        return False
    want = SHA256.get(code)
    return want is None or hashlib.sha256(data).hexdigest() == want
