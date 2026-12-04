"""
.. module:: xzipfile
    :platform: Darwin, Linux, Unix, Windows
    :synopsis: Module which contains functions for working with xzipfile compression.

.. moduleauthor:: Myron Walker <myron.walker@gmail.com>
"""

__author__ = "Myron Walker"
__copyright__ = "Copyright 2025, Code Craft AI LLC"
__credits__ = []

import os
import zipfile

def create_archive_of_folder(folder_to_archive: str, archive_file: str, compression_level: int = 7):
    """
        Creates a zip archive of a specified folder.

        :param folder_to_archive: The folder to create an archive of.
        :param archive_file: The full path to the zip archive file being created.
        :param compression_level: The compression level to use when creating the archive.
    """

    archive_file = os.path.abspath(archive_file)
    archive_realpath = os.path.realpath(archive_file)

    dest_folder = os.path.dirname(archive_file)

    if not os.path.exists(dest_folder):
        os.makedirs(dest_folder)

    with zipfile.ZipFile(archive_file, mode='w', compression=zipfile.ZIP_DEFLATED, compresslevel=compression_level) as zf:

        sroot_path_len = len(folder_to_archive)

        for dirpath, _, filenames in os.walk(folder_to_archive, topdown=True):

            dirleaf = dirpath[sroot_path_len:].lstrip(os.sep)

            for fname in filenames:

                filefull = os.path.join(dirpath, fname)

                # Never add the archive being written when it sits inside the archived folder.
                if os.path.realpath(filefull) == archive_realpath:
                    continue
                
                afile = fname
                if dirleaf != "":
                    afile = os.path.join(dirleaf, fname)
                
                zf.write(filefull, afile)

    return