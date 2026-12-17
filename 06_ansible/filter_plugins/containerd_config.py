"""Validate generated containerd defaults and enable systemd cgroups for runc.

Pure functions intentionally avoid Ansible imports so compatibility tests can run
without installing Ansible on the artifact-building host. Controller Python >=3.11.
"""
import re
import tomllib


def runtime_config(text):
    try:
        config = tomllib.loads(text)
        version = config.get('version')
        if version not in (2, 3):
            raise ValueError('Only containerd config versions 2 and 3 are supported.')
        disabled = config.get('disabled_plugins', [])
        if not isinstance(disabled, list) or any(
            str(p) == 'cri' or str(p).endswith('.cri') or str(p).startswith('io.containerd.cri.v1') for p in disabled
        ):
            raise ValueError('CRI must not be disabled.')
        name = 'io.containerd.grpc.v1.cri' if version == 2 else 'io.containerd.cri.v1.runtime'
        runtime = config['plugins'][name]['containerd']
        if runtime.get('default_runtime_name', 'runc') != 'runc':
            raise ValueError('Only the default runc runtime is supported.')
        runc = runtime['runtimes']['runc']
        if runc.get('runtime_type') != 'io.containerd.runc.v2':
            raise ValueError('Expected the io.containerd.runc.v2 runtime.')
        return runc['options']
    except (KeyError, tomllib.TOMLDecodeError, TypeError) as error:
        raise ValueError('Unrecognized containerd default configuration; no configuration should be written.') from error


def systemd_config(text):
    options = runtime_config(text)
    if type(options.get('SystemdCgroup')) is not bool:
        raise ValueError('A boolean SystemdCgroup option is required.')
    rendered = re.sub(r'(?m)^([ \t]*SystemdCgroup[ \t]*=[ \t]*)false(?=[ \t]*(?:#.*)?$)',
                      r'\g<1>true', text)
    if runtime_config(rendered).get('SystemdCgroup') is not True:
        raise ValueError('Could not configure the runc systemd cgroup driver.')
    return rendered.rstrip() + '\n'


def systemd_ready(text):
    return runtime_config(text).get('SystemdCgroup') is True


def cri_ready(text):
    rows = [line.split() for line in text.splitlines()]
    old = [r for r in rows if len(r) >= 4 and r[0] == 'io.containerd.grpc.v1' and r[1] == 'cri']
    new = [r for r in rows if len(r) >= 4 and r[0] == 'io.containerd.cri.v1' and r[1] in ('images', 'runtime')]
    if old:
        return len(old) == 1 and old[0][-1] == 'ok'
    return {r[1] for r in new} == {'images', 'runtime'} and all(r[-1] == 'ok' for r in new)


def image_ready(text, image_name):
    rows = [line.split() for line in text.splitlines()]
    matches = [row for row in rows if row and row[0] == image_name]
    return len(matches) == 1 and 'complete' in matches[0][1:] and 'incomplete' not in matches[0][1:]


def sandbox_image(text):
    config = tomllib.loads(text)
    if config.get('version') == 3:
        return config['plugins']['io.containerd.cri.v1.images']['pinned_images']['sandbox']
    if config.get('version') == 2:
        return config['plugins']['io.containerd.grpc.v1.cri']['sandbox_image']
    raise ValueError('Unsupported containerd configuration version')


def sandbox_config(text, image):
    if image != 'registry.k8s.io/pause:3.10.2':
        raise ValueError('Only the reviewed preloaded sandbox image is allowed')
    version = tomllib.loads(text).get('version')
    if version not in (2, 3): raise ValueError('Unsupported containerd configuration version')
    plugin = 'io.containerd.cri.v1.images' if version == 3 else 'io.containerd.grpc.v1.cri'
    suffix = r'\.pinned_images' if version == 3 else ''
    key = 'sandbox' if version == 3 else 'sandbox_image'
    section = re.compile(r'(?m)^[ \t]*\[plugins\.[\"\x27]' + re.escape(plugin) + r'[\"\x27]' + suffix + r'\][ \t]*$')
    matches = list(section.finditer(text))
    if len(matches) != 1:
        raise ValueError('Expected one existing CRI sandbox configuration section')
    start = matches[0].end(); next_section = re.search(r'(?m)^[ \t]*\[', text[start:])
    end = start + next_section.start() if next_section else len(text)
    body, count = re.subn(r'(?m)^([ \t]*' + key + r'[ \t]*=[ \t]*).+$',
                         lambda m: m[1] + '"' + image + '"', text[start:end])
    if count != 1: raise ValueError('Expected one existing sandbox image setting')
    result = text[:start] + body + text[end:]
    if sandbox_image(result) != image or not systemd_ready(result):
        raise ValueError('Sandbox/cgroup configuration validation failed')
    return result


class FilterModule:
    def filters(self):
        return dict(containerd_systemd_config=systemd_config,
                    containerd_systemd_ready=systemd_ready,
                    containerd_cri_ready=cri_ready,
                    containerd_image_ready=image_ready,
                    containerd_sandbox_image=sandbox_image,
                    containerd_sandbox_config=sandbox_config)
