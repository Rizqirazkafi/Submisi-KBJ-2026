"""Compare a cover with a restored sticker.

Preferred entrypoint: ``verify_pair``. Level 1 is the extracted message.
Levels 2–4 compare the cover with the restored file.
"""

from __future__ import annotations

from dataclasses import dataclass

from stegiano_core.lottie_model import iter_numbers
from stegiano_core.tgs_io import dump_json, gzip_bytes, load_tgs


@dataclass
class VerifyReport:
    level1_message: bool | None
    level2_numeric: bool
    level3_json: bool
    level4_tgs: bool
    details: list[str]

    @property
    def passed(self) -> bool:
        numeric_ok = self.level2_numeric and self.level3_json
        message_ok = self.level1_message is not False
        return numeric_ok and message_ok


def verify_pair(
    cover: bytes,
    restored: bytes,
    original_message: bytes | None = None,
    extracted_message: bytes | None = None,
) -> VerifyReport:
    """Level 3 and 4 use this package's serializer and gzip, not a foreign packer."""
    details: list[str] = []
    level1: bool | None = None
    if original_message is not None and extracted_message is not None:
        level1 = original_message == extracted_message
        details.append("level 1 pesan " + ("sama" if level1 else "beda"))
    cover_doc, _cover_raw = load_tgs(cover)
    restored_doc, restored_raw = load_tgs(restored)
    cover_numbers = [num.decimal() for num in iter_numbers(cover_doc)]
    restored_numbers = [num.decimal() for num in iter_numbers(restored_doc)]
    level2 = cover_numbers == restored_numbers
    details.append("level 2 numerik " + ("sama" if level2 else "beda"))
    cover_dump = dump_json(cover_doc)
    restored_dump = dump_json(restored_doc)
    level3 = cover_dump == restored_dump == restored_raw
    details.append("level 3 byte JSON " + ("sama" if level3 else "beda"))
    level4 = gzip_bytes(cover_dump.encode("utf-8")) == gzip_bytes(restored_dump.encode("utf-8")) == restored
    details.append("level 4 byte tgs " + ("sama" if level4 else "beda"))
    return VerifyReport(level1, level2, level3, level4, details)
