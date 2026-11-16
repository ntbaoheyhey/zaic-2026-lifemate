"""Read pinned session output paths and bounded metadata without model bodies."""
from pathlib import Path, PurePosixPath

import requests


def validate_name(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or '..' in path.parts or '\\' in name or str(path) != name:
        raise ValueError('Output path is not a canonical relative name')
    return name


def session_files(api, kernel):
    from kagglesdk.kernels.types.kernels_api_service import (
        ApiListKernelSessionOutputRequest,
    )

    owner, slug, version = api.parse_kernel_string(kernel)
    if str(version) != '1':
        raise ValueError('Require pinned notebook version1')
    token, seen, files = None, set(), {}
    with api.build_kaggle_client() as client:
        while True:
            request = ApiListKernelSessionOutputRequest()
            request.user_name, request.kernel_slug = owner, slug
            request.version_label = api._kernel_version_label(version)
            api._set_paging(request, 100, token)
            page = client.kernels.kernels_api_client.list_kernel_session_output(request)
            for item in page.files or []:
                name = validate_name(item.file_name)
                if name in files:
                    raise ValueError('Duplicate full output path')
                files[name] = item.url
            token = page.next_page_token
            if not token:
                return files
            if token in seen or len(seen) >= 100:
                raise ValueError('Invalid output pagination')
            seen.add(token)


def content_length(url):
    with requests.get(url, stream=True, timeout=30) as response:
        if response.status_code != 200:
            raise ValueError(f'Session output header request returned HTTP{response.status_code}')
        value = response.headers.get('Content-Length', '')
        if not value.isdecimal():
            raise ValueError('Remote output length is absent or invalid')
        return int(value)


def write_bounded(chunks, target, expected, cap):
    target = Path(target)
    if type(expected) is not int or not 0 <= expected <= cap:
        raise ValueError('Metadata length exceeds the allowed limit')
    if target.exists():
        if target.stat().st_size != expected:
            raise ValueError('Preserve inconsistent existing metadata')
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + '.part')
    assert not partial.exists(), 'Preserve incomplete transfer for diagnosis'
    count = 0
    with partial.open('xb') as stream:
        for chunk in chunks:
            count += len(chunk)
            if count > expected or count > cap:
                raise ValueError('Metadata body exceeds its declared length')
            stream.write(chunk)
    if count != expected:
        raise ValueError('Metadata body is truncated')
    partial.rename(target)


def fetch_metadata(url, target, expected, cap=8 * 2**20):
    if not 0 <= expected <= cap:
        raise ValueError('Metadata is too large before download')
    with requests.get(url, stream=True, timeout=30) as response:
        if response.status_code != 200:
            raise ValueError(f'Metadata request returned HTTP{response.status_code}')
        write_bounded(response.iter_content(chunk_size=64 * 1024), target, expected, cap)
