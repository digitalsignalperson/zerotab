"""The checks of a plan, without a browser."""

import copy
import json

import pytest

from zerotab import plan

STATE = {
    'browser': 'chromium-1', 'groups': [],
    'windows': [{'id': 1, 'tabs': [{'id': 12, 'url': 'https://a.example/?token=x', 'title': 'A'},
                                   {'id': 13, 'url': 'https://b.example/', 'title': 'B'}]}],
    'bookmarks': [{'id': '0', 'title': '', 'children': [
        {'id': '5', 'title': 'Folder', 'children': [
            {'id': '6', 'title': 'C', 'url': 'https://c.example/'}]}]}],
}


def problems(*steps, new=STATE):
    return plan.check(list(enumerate(steps, 2)), STATE, new)


def test_good_plan_and_references():
    steps = [{'call': 'bookmarks.create', 'args': [{'title': 'New'}], 'as': 'f'},
             {'call': 'bookmarks.move', 'args': ['6', {'parentId': '$f.id'}]},
             {'call': 'tabs.remove', 'args': [[12, 13]]}]
    assert problems(*steps) == []
    assert plan.resolve(steps[1]['args'], {'f': {'id': '9'}}) == ['6', {'parentId': '9'}]


@pytest.mark.parametrize('step, text', [
    ({'call': 'tabs.remove', 'args': [[99]]}, 'not in the dump'),
    ({'call': 'tabs.remove', 'args': [['12']]}, 'not in the dump'),
    ({'call': 'history.deleteAll', 'args': [{}]}, 'not an allowed call'),
    ({'call': 'tabs.create', 'args': [{'url': 'file:///etc/passwd'}]}, 'only http'),
    ({'call': 'windows.create', 'args': [{'url': ['https://a.example', 'file:///x']}]}, 'only http'),
    ({'call': 'bookmarks.move', 'args': ['6', {'parentId': '$f.id'}]}, 'no earlier'),
    ({'call': 'tabs.group', 'args': [5]}, 'wrong args'),
])
def test_refused(step, text):
    assert text in problems(step)[0]


def test_changed_since_the_dump():
    new = copy.deepcopy(STATE)
    new['windows'][0]['tabs'][0]['url'] = 'https://other.example/'
    new['bookmarks'][0]['children'][0]['children'].append({'id': '7', 'title': 'D'})
    assert 'changed' in problems({'call': 'tabs.remove', 'args': [[12]]}, new=new)[0]
    assert 'changed' in problems({'call': 'bookmarks.removeTree', 'args': ['5']}, new=new)[0]


def test_vivaldi_has_no_groups():
    vivaldi = {**STATE, 'browser': 'vivaldi-1'}
    assert problems({'call': 'tabs.group', 'args': [{'tabIds': [12]}]}, new=vivaldi)
    assert 'tabs.group' not in plan.prompt(vivaldi, 'x') and 'tabs.group' in plan.prompt(STATE, 'x')


def test_dump_hides_queries():
    assert 'token' not in plan.render(STATE, 'x', False)
    assert 'token' in plan.render(STATE, 'x', True)


def test_plan_needs_a_known_dump():
    with pytest.raises(plan.PlanError):
        plan.load(json.dumps({'dump': 'dump-../../x'}))
