"""Read standard ZIP and Mozilla's front-indexed omnijar with the standard library."""

import io
import struct
import zipfile


def open_omnijar(data):
    try:
        return zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        pass
    # In Mozilla's optimized layout the original file offsets remain absolute.
    # Copy the leading directory to the end for zipfile, preserving those offsets.
    end = struct.Struct("<4s4H2LH")
    if len(data) < end.size:
        raise zipfile.BadZipFile("missing omnijar end of directory")
    fields = list(end.unpack_from(data, len(data) - end.size))
    signature, disk, first_disk, entries_on_disk, entries, size, offset, comment = fields
    if (signature != b"PK\x05\x06" or disk or first_disk or entries_on_disk != entries
            or not entries or comment or offset != 4 or data[offset:offset + 4] != b"PK\x01\x02"
            or offset + size > len(data) - end.size):
        raise zipfile.BadZipFile("unrecognized omnijar directory")
    directory = data[offset:offset + size]
    fields[6] = len(data) - end.size
    return zipfile.ZipFile(io.BytesIO(data[:-end.size] + directory + end.pack(*fields)))
