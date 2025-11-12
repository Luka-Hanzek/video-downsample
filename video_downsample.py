#! /usr/bin/python3

import argparse
import os
import subprocess
import sys
import json


def fileHasVideoStream(file_path):
    args = ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=codec_name,codec_type', '-of', 'json', file_path]
    try:
        subprocess_result = subprocess.run(args, capture_output=True, check=True, text=True)
    except subprocess.CalledProcessError as e:
        return False

    data = json.loads(subprocess_result.stdout)
    if not data['streams']: return False
    try:
        return data['streams'][0]['codec_name'].lower() in ['h264', 'h265', 'hevc']
    except json.JSONDecodeError:
        return False


def get_video_resolution(file_path):
    args = ['ffprobe', '-select_streams', 'v:0', '-v', 'error', '-show_entries', 'stream=width,height', '-of', 'json', file_path]
    try:
        subprocess_result = subprocess.run(args, capture_output=True, check=True, text=True)
    except subprocess.CalledProcessError as e:
        return (None, None)

    data = json.loads(subprocess_result.stdout)
    try:
        stream = data['streams'][0]
        return stream['width'], stream['height']
    except json.JSONDecodeError:
        return (None, None)

AVAILABLE_LENS_CORRECTIONS = {
    '1': 'Wide angle converter',
}

def check_lens_correction(value: str):
    if value not in AVAILABLE_LENS_CORRECTIONS:
        raise argparse.ArgumentTypeError(f'Invalid lens correction. Available options: {", ".join(f"{k}={v}" for k,v in AVAILABLE_LENS_CORRECTIONS.items())}')
    return value

if __name__ == '__main__':
    arg_parser = argparse.ArgumentParser()
    arg_parser.add_argument('-f', required=True, type=str, help='Input folder containing video files.')
    arg_parser.add_argument('-o', type=str, default=None, help='Output folder for downsampled videos. Defaults to a "1080p" subfolder in the input folder.')
    arg_parser.add_argument('--lens-correction', required=False, type=check_lens_correction, default=None, help='Apply lens correction during downsampling.')
    arg_parser.add_argument('--delete-original', action='store_true', help='Delete original file after downsample.')
    arg_parser.add_argument('--overwrite', action='store_true', help='Overwrite existing files in output folder.')
    arg_parser.add_argument('--preset', type=str, default='fast', help='FFmpeg preset to use for encoding. Defaults to "fast".')
    cli_args = arg_parser.parse_args()

    input_folder = cli_args.f
    if not cli_args.o:
        cli_args.o = os.path.join(input_folder, '1080p')

    output_directory = cli_args.o

    print(f"OUTPUT DIRECTORY: {os.path.abspath(output_directory)}")

    for file_name in (x for x in os.listdir(input_folder) if os.path.isfile(os.path.join(input_folder, x))):
        file_path = os.path.join(input_folder, file_name)
        if not fileHasVideoStream(file_path):
            continue

        video_resolution = get_video_resolution(file_path)
        if not (video_resolution in [(3840, 2160), (2160, 3840)]):
            print(f"Skipping {file_path}, resolution is not 4K.")
            continue

        if not os.path.exists(output_directory):
            os.mkdir(output_directory)

        print(f"Processing: {file_path}")

        name, extension = os.path.splitext(file_name)
        converted_file_name = f'{f"{name}_1080p"}.mp4'
        converted_file_path = os.path.join(output_directory, converted_file_name)

        if os.path.exists(converted_file_path) and not cli_args.overwrite:
            print(f"file {converted_file_path} already exists.")
            continue

        filter = 'scale=1920:1080'
        if cli_args.lens_correction:
            filter = 'lenscorrection=k1=-0.1:k2=0,' + filter
        args = ['ffmpeg', '-i', file_path, '-movflags', 'use_metadata_tags', '-map_metadata', '0', '-vf', filter, '-c:a', 'aac', '-crf', '15', '-preset', cli_args.preset, converted_file_path]
        if cli_args.overwrite:
            args.append('-y')
        else:
            args.append('-n')
        
        try:
            # args = ['bash', '/home/luka/temp/process.sh']
            proc = subprocess.Popen(
                args,
                stderr=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                bufsize=1,
            )

            while True:
                line = proc.stderr.readline().strip()
                if not line:
                    print("\n", end='\r')
                    break
                else:
                    if "frame=" in line:
                        print(line, end='\r')
        except Exception as e:
            print(f"Error processing {file_path}: {e}", file=sys.stderr)
            continue
        else:
            if cli_args.delete_original:
                os.remove(file_path)
        finally:
            print(" " * 100, end='\r')
            proc.wait()
            proc.stderr.close()

