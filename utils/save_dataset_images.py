#
# For licensing see accompanying LICENSE file.
# Copyright (C) 2025 Apple Inc. All Rights Reserved.
#

import copy
import concurrent.futures
import filetype
import io
import logging
import os
from PIL import Image, UnidentifiedImageError
import requests

import pandas as pd
import tqdm

logging.basicConfig()
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def save_bytes_as_file(file_bytes: bytes, base_save_path: str) -> str:
    """
    Saves a given byte string as a jpg or png if possible

    Args:
        file_bytes: The byte string to save
        base_save_path: base name for the file.

    Returns:
        str: The full path to the saved file, if saved. Otherwise, None

    Raises:
        ValueError: If file_bytes is not of type bytes or an invalid conversion target is given.
        IOError: If there's an issue writing the file to disk.
    """
    if not isinstance(file_bytes, bytes):
        raise ValueError("Input 'file_bytes' must be a bytes object.")
    
    original_file_bytes = file_bytes
    detected_extension = "bin" # default fallback extension, if bin will mark for retry
    output_format_for_pillow = None

    try:
        img_stream = io.BytesIO(original_file_bytes)
        img = Image.open(img_stream)
        img.verify()
        img.seek(0)

        # try to convert to png if WebP
        if img.format == 'WEBP':
            logger.info(f"Detected WebP image. Converting to PNG...")
            img = img.convert('RGBA')
            temp_buffer = io.BytesIO()
            output_format_for_pillow = 'PNG'
            img.save(temp_buffer, format=output_format_for_pillow)
            detected_extension = 'png'
            file_bytes = temp_buffer.getvalue() # Update file_bytes to the converted bytes
            logger.info(f"Image successfully converted and ready to be saved as .{detected_extension}")

        else:
            # It's a non WebP image
            detected_extension = img.format.lower()
            if detected_extension == 'jpeg':
                detected_extension = 'jpg'
            logger.info(f"Detected image type with Pillow: {img.format} (.{detected_extension})")
            # if no change to file_bytes, use original
            
    except (UnidentifiedImageError, IOError, ValueError) as e:
        # If Pillow can't open stream, fall back to filetype.guess
        logger.info(f"Pillow could not process bytes as an image ({e}). Falling back to general filetype detection.")
        kind = filetype.guess(original_file_bytes)
        if kind:
            detected_extension = kind.extension
            if detected_extension.lower() not in {'png', 'jpg', 'jpeg'}:
                logger.info(f"Detected unsupported file type. Marking sample for retry...")
                return None
            else: 
                logger.info(f"Detected generic file type with python-filetype: {kind.mime} (.{detected_extension})")
        else:
            logger.info("Could not detect file type. Please manually check the link.")
            return None

    full_file_path = f"{base_save_path}.{detected_extension}"

    # 
    try:
        with open(full_file_path, 'wb') as f:
            f.write(file_bytes)
        logger.info(f"File saved successfully to: {full_file_path}")
        return full_file_path
    except IOError as e:
        logger.error(f"Error saving file: {e}")
        raise # raise the exception after logging


def safe_request(link: str) -> requests.Response:
    """
    Safe wrapper around requests that has time limit

    Args:
        link: url to try to get response from
        
    Returns:
        response if successful, otherwise 404 or None
    """
    def _do_request():
        response = None
        try:
            response =  sess.get(link, headers={"Connection": "close"}, timeout=(5, 5), proxies={"http": None, "https": None})
            return response
        except Exception as e:
            return response

    # run in limited thread to avoid hangs
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_do_request)
        try:
            return future.result(timeout=10)
        except concurrent.futures.TimeoutError:
            return None



def download_image(local_image_save_path: str, link: str, uuid: str):
    request = safe_request(link)
    if request == None:
        request = safe_request(link)
    local_file_path_no_ext = os.path.join(local_image_save_path, uuid)
    local_file_path = save_bytes_as_file(request.content, local_file_path_no_ext)
    return local_file_path



def run(path_to_data: str, local_image_save_path: str, updated_data_path: str) -> None:
    """
    Main runner to download images and add in local path to the data file

    Args:
        path_to_data: path to the original data csv with links
        local_image_save_path: local path to save downloaded images to
        updated_data_path: save path of updated data csv with local iamge paths

    Returns:
        None, but saves csv to path provided.
    """
    data_df = pd.read_csv(path_to_data)

    new_infos = []
    new_info_template = {
        'uuid': '',
        'local_path': '',
    }

    for i, row in tqdm.tqdm(data_df.iterrows(), total=len(data_df), desc="Processing rows"):
        if isinstance(row['web_path'], str):
            try:
                new_local_path = download_image(local_image_save_path, row['web_path'], row['uuid'])
                new_info = copy.deepcopy(new_info_template)
                new_info['uuid'] = row['uuid']
                new_info['local_path'] = new_local_path if  new_local_path != None else 'manually retry download'
                new_infos.append(new_info)
            except:
                new_info = copy.deepcopy(new_info_template)
                new_info['uuid'] = row['uuid']
                new_info['local_path'] = 'manually retry download'
                new_infos.append(new_info)

        else:
            continue
    
    new_df = pd.DataFrame(new_infos)

    merged_df = pd.merge(data_df, new_df, on='uuid', how='left')

    # update the csv in place with the downloaded image links
    merged_df.to_csv(updated_data_path)


if __name__ == '__main__':
    # Update paths here
    path_to_data = ''
    local_image_save_path = ''
    updated_data_path = ''

    sess = requests.Session()
    run(path_to_data, local_image_save_path, updated_data_path)






