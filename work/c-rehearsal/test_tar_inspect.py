"""Memory-only parser fixtures; no image is built or saved."""

import gzip
import hashlib
import io
import json
import tarfile
import unittest

from tar_inspect import (
    inspect_archive,
    resolved_entry,
    scan_content,
    unlisted_weights,
    weight_checks,
)


def archive(entries, links=()):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as out:
        for name, content in entries:
            info = tarfile.TarInfo(name)
            info.size = len(content)
            out.addfile(info, io.BytesIO(content))
        for name, target, kind in links:
            info = tarfile.TarInfo(name)
            info.type, info.linkname = kind, target
            out.addfile(info)
    return stream.getvalue()


class StreamingInspectionTests(unittest.TestCase):
    def test_code_directory_symlink_resolves_required_files_and_model_pins(self):
        files = [
            ("opt/lifemate/predict.sh", b"predict"),
            ("opt/lifemate/predict_notebook.ipynb", b"{}"),
            ("opt/lifemate/start_jupyter.sh", b"jupyter"),
            ("opt/lifemate/training_code/README.md", b"method"),
            ("opt/lifemate/package/models/llm/model.safetensors", b"fixture"),
        ]
        layer = archive(files, [("code", "/opt/lifemate", tarfile.SYMTYPE)])
        outer = archive(
            [
                ("base/layer.tar", layer),
                ("manifest.json", b'[{"Layers":["base/layer.tar"]}]'),
            ]
        )
        result = inspect_archive(io.BytesIO(outer))
        self.assertTrue(all(result["required"].values()))
        self.assertEqual(
            result["required_resolution"]["code/predict.sh"]["resolved_path"],
            "opt/lifemate/predict.sh",
        )
        release = {
            "models": {
                "llm": {
                    "files_bytes": {"model.safetensors": 7},
                    "files_sha256": {
                        "model.safetensors": hashlib.sha256(b"fixture").hexdigest()
                    },
                }
            }
        }
        checks = weight_checks(release, result["final_files"])
        self.assertTrue(all(row["pass"] for row in checks.values()))
        self.assertEqual(unlisted_weights(result["candidates"], checks), [])
        self.assertEqual(result["candidates"][0]["scope"], "code")

    def test_relative_links_and_hardlinks_use_container_root(self):
        layer = archive(
            [("opt/lifemate/real.sh", b"predict")],
            [
                ("code", "opt/lifemate", tarfile.SYMTYPE),
                ("opt/lifemate/predict.sh", "../lifemate/alias.sh", tarfile.SYMTYPE),
                ("opt/lifemate/alias.sh", "opt/lifemate/real.sh", tarfile.LNKTYPE),
            ],
        )
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("base/layer.tar", layer),
                        ("manifest.json", b'[{"Layers":["base/layer.tar"]}]'),
                    ]
                )
            )
        )
        self.assertTrue(result["required"]["code/predict.sh"])
        self.assertEqual(
            result["required_resolution"]["code/predict.sh"]["sha256"],
            hashlib.sha256(b"predict").hexdigest(),
        )

    def test_link_cycles_and_dangling_links_cannot_pass_required_checks(self):
        for links in [
            [("code", "/missing", tarfile.SYMTYPE)],
            [
                ("code", "/loop", tarfile.SYMTYPE),
                ("loop", "/code", tarfile.SYMTYPE),
            ],
        ]:
            with self.subTest(links=links):
                layer = archive([], links)
                result = inspect_archive(
                    io.BytesIO(
                        archive(
                            [
                                ("base/layer.tar", layer),
                                ("manifest.json", b'[{"Layers":["base/layer.tar"]}]'),
                            ]
                        )
                    )
                )
                self.assertFalse(any(result["required"].values()))

    def test_deleted_target_cannot_pass_through_a_surviving_code_link(self):
        base = archive(
            [("opt/lifemate/predict.sh", b"predict")],
            [("code", "/opt/lifemate", tarfile.SYMTYPE)],
        )
        top = archive([("opt/.wh.lifemate", b"")])
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("base/layer.tar", base),
                        ("top/layer.tar", top),
                        (
                            "manifest.json",
                            b'[{"Layers":["base/layer.tar","top/layer.tar"]}]',
                        ),
                    ]
                )
            )
        )
        self.assertFalse(result["required"]["code/predict.sh"])

    def test_hardlink_retains_original_bytes_after_target_changes_or_disappears(self):
        base = archive(
            [("opt/lifemate/original.sh", b"original")],
            [("code/predict.sh", "opt/lifemate/original.sh", tarfile.LNKTYPE)],
        )
        for changes in [
            [("opt/lifemate/original.sh", b"replacement")],
            [("opt/lifemate/.wh.original.sh", b"")],
        ]:
            with self.subTest(changes=changes):
                result = inspect_archive(
                    io.BytesIO(
                        archive(
                            [
                                ("base/layer.tar", base),
                                ("top/layer.tar", archive(changes)),
                                (
                                    "manifest.json",
                                    b'[{"Layers":["base/layer.tar","top/layer.tar"]}]',
                                ),
                            ]
                        )
                    )
                )
                self.assertTrue(result["required"]["code/predict.sh"])
                self.assertEqual(
                    result["required_resolution"]["code/predict.sh"]["sha256"],
                    hashlib.sha256(b"original").hexdigest(),
                )

    def test_file_parent_and_links_outside_image_do_not_resolve_host_files(self):
        tree = {
            "code": {"type": "file", "sha256": "unused"},
            "code/predict.sh": {"type": "file", "sha256": "unreachable"},
        }
        self.assertIn("resolution_error", resolved_entry(tree, "code/predict.sh"))
        tree["code"] = {"type": "symlink", "link": "/../../host-only"}
        entry = resolved_entry(tree, "code/predict.sh")
        self.assertEqual(entry["resolved_path"], "host-only/predict.sh")
        self.assertNotIn("sha256", entry)

    def test_alias_does_not_hide_overwritten_or_unlisted_weights(self):
        actual = "opt/lifemate/package/models/llm/model.safetensors"
        checks = {
            "code/package/models/llm/model.safetensors": {
                "resolved_path": actual,
                "expected_sha256": "selected",
            }
        }
        candidates = [
            {
                "path": path,
                "layer": layer,
                "flags": ["possible_model_weights"],
                "sha256": pin,
            }
            for path, layer, pin in [
                (actual, "old/layer.tar", "earlier"),
                (actual, "new/layer.tar", "selected"),
                ("cache/model.safetensors", "old/layer.tar", "base"),
            ]
        ]
        flagged = unlisted_weights(candidates, checks)
        self.assertEqual(
            [(row["path"], row["reason"]) for row in flagged],
            [(actual, "different_layer_weight"), ("cache/model.safetensors", "unlisted_path")],
        )

    def test_extensionless_text_is_scanned_but_binary_bytes_are_only_hashed(self):
        text = b"HF_TOKEN=" + b"invented" * 3 + b"\n"
        raw = archive([("code/config", text), ("code/opaque.bin", b"\0" + text)])
        manifest = [{"Layers": ["base/layer.tar"]}]
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [("base/layer.tar", raw), ("manifest.json", json.dumps(manifest).encode())]
                )
            )
        )
        self.assertEqual(len(result["candidates"]), 1)
        self.assertEqual(result["candidates"][0]["path"], "code/config")
        self.assertEqual(
            result["candidates"][0]["text_match_counts"], {"credential_assignment": 1}
        )
        self.assertEqual(
            result["final_files"]["code/opaque.bin"]["sha256"],
            hashlib.sha256(b"\0" + text).hexdigest(),
        )
        self.assertNotIn("invented", json.dumps(result))

    def test_link_target_host_path_is_scanned_without_following_it(self):
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as out:
            info = tarfile.TarInfo("code/config-link")
            info.type, info.linkname = tarfile.SYMTYPE, "/home/example/config"
            out.addfile(info)
        manifest = [{"Layers": ["base/layer.tar"]}]
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("base/layer.tar", stream.getvalue()),
                        ("manifest.json", json.dumps(manifest).encode()),
                    ]
                )
            )
        )
        self.assertEqual(result["candidates"][0]["text_match_counts"], {"host_path": 1})
        self.assertIsNone(result["candidates"][0]["sha256"])

    def test_text_probe_handles_a_split_unicode_character(self):
        text = b"x" * 8191 + "ệ".encode() + b" /home/example/config"
        pin, counts = scan_content(io.BytesIO(text), text=None)
        self.assertEqual(pin, hashlib.sha256(text).hexdigest())
        self.assertEqual(counts, {"host_path": 1})

    def test_manifest_order_whiteouts_and_deleted_text_are_checked(self):
        base = archive(
            [
                ("code/obsolete.txt", b"/home/example/old"),
                ("code/start_jupyter.sh", b"start"),
                ("code/training_code/README.md", b"training description"),
            ]
        )
        top = archive(
            [
                ("code/.wh.obsolete.txt", b""),
                ("code/predict.sh", b"predict"),
                ("code/predict_notebook.ipynb", b"{}"),
            ]
        )
        manifest = [
            {"Config": "config.json", "Layers": ["base/layer.tar", "top/layer.tar"]}
        ]
        outer = archive(
            [
                ("top/layer.tar", top),
                ("base/layer.tar", base),
                ("manifest.json", json.dumps(manifest).encode()),
            ]
        )
        result = inspect_archive(io.BytesIO(outer))
        self.assertTrue(all(result["required"].values()))
        self.assertNotIn("code/obsolete.txt", result["final_files"])
        self.assertEqual(result["candidates"][0]["text_match_counts"], {"host_path": 1})

    def test_missing_layer_cannot_produce_a_clean_report(self):
        outer = archive([("manifest.json", b'[{"Layers":["missing/layer.tar"]}]')])
        with self.assertRaisesRegex(ValueError, "uninspected"):
            inspect_archive(io.BytesIO(outer))

    def test_traversal_is_rejected_without_extracting(self):
        with self.assertRaisesRegex(ValueError, "traversal"):
            inspect_archive(io.BytesIO(archive([("../escape", b"x")])))

    def test_opaque_directory_keeps_current_layer_children(self):
        base = archive([("code/folder/old.txt", b"old")])
        top = archive(
            [("code/folder/new.txt", b"new"), ("code/folder/.wh..wh..opq", b"")]
        )
        manifest = [{"Layers": ["base/layer.tar", "top/layer.tar"]}]
        outer = archive(
            [
                ("base/layer.tar", base),
                ("top/layer.tar", top),
                ("manifest.json", json.dumps(manifest).encode()),
            ]
        )
        result = inspect_archive(io.BytesIO(outer))
        self.assertNotIn("code/folder/old.txt", result["final_files"])
        self.assertIn("code/folder/new.txt", result["final_files"])

    def test_file_replaces_implicit_directory_without_removing_prefix_sibling(self):
        base = archive(
            [("code/folder/nested/old", b"old"), ("code/folder-extra/keep", b"keep")]
        )
        top = archive([("code/folder", b"replacement")])
        manifest = [{"Layers": ["base/layer.tar", "top/layer.tar"]}]
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("base/layer.tar", base),
                        ("top/layer.tar", top),
                        ("manifest.json", json.dumps(manifest).encode()),
                    ]
                )
            )
        )
        self.assertEqual(
            set(result["final_files"]), {"code/folder", "code/folder-extra/keep"}
        )
        self.assertEqual(
            result["final_files"]["code/folder"]["sha256"],
            hashlib.sha256(b"replacement").hexdigest(),
        )

    def test_whiteout_of_implicit_directory_preserves_new_same_layer_descendants(self):
        base = archive(
            [("code/folder/nested/old", b"old"), ("code/folder-extra/keep", b"keep")]
        )
        top = archive(
            [("code/folder/new", b"new"), ("code/.wh.folder", b"")]
        )
        manifest = [{"Layers": ["base/layer.tar", "top/layer.tar"]}]
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("base/layer.tar", base),
                        ("top/layer.tar", top),
                        ("manifest.json", json.dumps(manifest).encode()),
                    ]
                )
            )
        )
        self.assertEqual(
            set(result["final_files"]),
            {"code/folder/new", "code/folder-extra/keep"},
        )

    def test_compressed_oci_blob_and_its_crc(self):
        raw = archive([("code/predict.sh", b"predict")])
        name = "blobs/sha256/" + "a" * 64
        manifest = json.dumps([{"Layers": [name]}]).encode()
        blob = gzip.compress(raw)
        outer = archive([(name, blob), ("manifest.json", manifest)])
        result = inspect_archive(io.BytesIO(outer))
        self.assertTrue(result["required"]["code/predict.sh"])
        broken = blob[:-8] + bytes([blob[-8] ^ 1]) + blob[-7:]
        outer = archive([(name, broken), ("manifest.json", manifest)])
        with self.assertRaises(gzip.BadGzipFile):
            inspect_archive(io.BytesIO(outer))

    def test_image_identity_and_environment_are_scanned_without_exposing_values(self):
        config = json.dumps(
            {
                "architecture": "amd64",
                "os": "linux",
                "rootfs": {},
                "config": {"Env": ["HF_TOKEN=" + "invented" * 3]},
            }
        ).encode()
        layer = archive([("code/predict.sh", b"predict")])
        manifest = [{"Config": "config.json", "Layers": ["base/layer.tar"]}]
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("config.json", config),
                        ("base/layer.tar", layer),
                        ("manifest.json", json.dumps(manifest).encode()),
                    ]
                )
            )
        )
        self.assertEqual(
            result["image_id"], "sha256:" + hashlib.sha256(config).hexdigest()
        )
        self.assertEqual(
            result["candidates"][0]["text_match_counts"], {"credential_assignment": 1}
        )
        self.assertNotIn("invented", json.dumps(result))

    def test_root_opaque_layer_removes_earlier_required_files(self):
        base = archive([("code/predict.sh", b"predict")])
        top = archive([(".wh..wh..opq", b""), ("code/new.txt", b"new")])
        manifest = [{"Layers": ["base/layer.tar", "top/layer.tar"]}]
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("base/layer.tar", base),
                        ("top/layer.tar", top),
                        ("manifest.json", json.dumps(manifest).encode()),
                    ]
                )
            )
        )
        self.assertFalse(result["required"]["code/predict.sh"])
        self.assertIn("code/new.txt", result["final_files"])

    def test_weight_manifest_cannot_pass_missing_size_or_wrong_contents(self):
        pin = hashlib.sha256(b"weight").hexdigest()
        release = {
            "models": {
                "llm": {
                    "files_sha256": {"model.safetensors": pin},
                    "files_bytes": {"model.safetensors": 6},
                }
            }
        }
        path = "code/package/models/llm/model.safetensors"
        entry = {"type": "file", "size": 6, "sha256": pin}
        self.assertTrue(weight_checks(release, {path: entry})[path]["pass"])
        self.assertFalse(
            weight_checks(release, {path: {**entry, "sha256": "0" * 64}})[path]["pass"]
        )
        del release["models"]["llm"]["files_bytes"]
        self.assertFalse(weight_checks(release, {path: entry})[path]["pass"])

    def test_deleted_base_cache_weights_still_need_review(self):
        cached = "root/.cache/huggingface/hub/model/model.safetensors"
        expected = "code/package/models/llm/model.safetensors"
        base = archive([(cached, b"base"), (expected, b"tuned")])
        top = archive([("root/.cache/.wh.huggingface", b"")])
        manifest = [{"Layers": ["base/layer.tar", "top/layer.tar"]}]
        result = inspect_archive(
            io.BytesIO(
                archive(
                    [
                        ("base/layer.tar", base),
                        ("top/layer.tar", top),
                        ("manifest.json", json.dumps(manifest).encode()),
                    ]
                )
            )
        )
        self.assertNotIn(cached, result["final_files"])
        self.assertIn(expected, result["final_files"])
        self.assertEqual(
            unlisted_weights(
                result["candidates"],
                {expected: {"expected_sha256": hashlib.sha256(b"tuned").hexdigest()}},
            ),
            [
                {
                    "layer": "base/layer.tar",
                    "path": cached,
                    "sha256": hashlib.sha256(b"base").hexdigest(),
                    "reason": "unlisted_path",
                }
            ],
        )

    def test_overwritten_weight_at_expected_path_is_not_hidden(self):
        path = "code/package/models/llm/model.safetensors"
        candidates = [
            {
                "path": path,
                "layer": "base/layer.tar",
                "flags": ["possible_model_weights"],
                "sha256": hashlib.sha256(b"base").hexdigest(),
            },
            {
                "path": path,
                "layer": "top/layer.tar",
                "flags": ["possible_model_weights"],
                "sha256": hashlib.sha256(b"tuned").hexdigest(),
            },
        ]
        flagged = unlisted_weights(
            candidates,
            {path: {"expected_sha256": hashlib.sha256(b"tuned").hexdigest()}},
        )
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0]["reason"], "different_layer_weight")
        self.assertEqual(flagged[0]["layer"], "base/layer.tar")


if __name__ == "__main__":
    unittest.main()
