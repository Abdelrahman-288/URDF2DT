"""Project save/open guards that run without the Qt window (the UI checks cover the rest)."""
import json
from pathlib import Path

import pytest

from urdf2dt.project_integrity import file_inventory, mesh_references, prune_recovery_drafts
from urdf2dt.projects import copy_mesh, prepare_project, save_project


def test_chain_label_has_no_mojibake():
    text = Path(__file__).resolve().parents[1].joinpath('urdf2dt-core', 'urdf2dt', 'projects.py').read_text(encoding='utf-8')
    assert 'â' not in text and '→' in text


def test_mtl_keywords_are_case_insensitive(tmp_path):
    mtl = tmp_path / 'body.mtl'
    mtl.write_text('newmtl a\nMap_Kd\tcolor.png\nBUMP normal.png\n')
    assert mesh_references(mtl) == ['color.png', 'normal.png']


def test_mtl_texture_options_rejected(tmp_path):
    mtl = tmp_path / 'body.mtl'
    mtl.write_text('map_Kd -s 2 2 2 color.png\n')
    with pytest.raises(ValueError, match='explicit dependency review'):
        mesh_references(mtl)


def test_copy_mesh_reports_missing_texture(tmp_path):
    (tmp_path / 'body.obj').write_text('mtllib body.mtl\nv 0 0 0\n')
    (tmp_path / 'body.mtl').write_text('map_Kd missing.png\n')
    with pytest.raises(ValueError, match='Missing material texture'):
        copy_mesh(tmp_path / 'body.obj', tmp_path / 'out')


def test_save_refuses_non_empty_destination(tmp_path):
    (tmp_path / 'occupied').mkdir()
    (tmp_path / 'occupied' / 'keep.txt').write_text('user file')
    with pytest.raises(ValueError, match='empty project folder'):
        save_project(None, tmp_path / 'occupied')
    assert (tmp_path / 'occupied' / 'keep.txt').read_text() == 'user file'


def test_open_rejects_tampered_source_before_loading(tmp_path):
    (tmp_path / 'source-original.urdf').write_text('<robot name="a"/>')
    (tmp_path / 'robot.urdf').write_text('<robot name="a"/>')
    data = {'schema_version': '1.0', 'kind': 'urdf2dt.project', 'include_assets': False,
            'file_sha256': None, 'source_sha256': 'x'}
    data['file_sha256'] = file_inventory(tmp_path)
    (tmp_path / 'project.json').write_text(json.dumps(data))
    (tmp_path / 'source-original.urdf').write_text('<robot name="edited"/>')
    with pytest.raises(ValueError, match='checksum mismatch'):
        prepare_project(tmp_path)


def test_open_rejects_unknown_project_kind(tmp_path):
    (tmp_path / 'project.json').write_text(json.dumps({'schema_version': '1.0', 'kind': 'other'}))
    with pytest.raises(ValueError, match='Unsupported project version'):
        prepare_project(tmp_path)


def test_recovery_keeps_newest_drafts_only(tmp_path):
    recovery = tmp_path / 'recovery'
    for i in range(25):
        draft = recovery / f'20261207-120{i:02d}-000000'
        draft.mkdir(parents=True)
        (draft / 'RECOVERY_DRAFT.json').write_text('{}')
    user_folder = recovery / 'not-a-draft'
    user_folder.mkdir()
    prune_recovery_drafts(recovery, keep=20)
    kept = sorted(p.name for p in recovery.iterdir() if p.name != 'not-a-draft')
    assert len(kept) == 20 and kept[0] == '20261207-12005-000000'
    assert user_folder.is_dir()


def test_batch_check_rejects_tampered_project(tmp_path):
    from urdf2dt.engineering import batch_check
    (tmp_path / 'source-original.urdf').write_text('<robot name="a"/>')
    (tmp_path / 'robot.urdf').write_text('<robot name="a"/>')
    data = {'schema_version': '1.0', 'kind': 'urdf2dt.project', 'include_assets': False}
    data['file_sha256'] = file_inventory(tmp_path)
    (tmp_path / 'project.json').write_text(json.dumps(data))
    (tmp_path / 'robot.urdf').write_text('<robot name="edited"/>')
    record = batch_check([tmp_path / 'project.json'])['robots'][0]
    assert record['valid'] is False and 'checksum mismatch' in record['error']
