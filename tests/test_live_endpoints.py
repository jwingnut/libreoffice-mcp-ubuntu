"""Call all 31 HTTP endpoints against tests/test.fodt; prints PASS/FAIL per check.

Needs the extension installed and soffice listening on port 2002 (see make_test_doc.py).
Starts the HTTP API via the extension service if it is not running.
"""
import json, os, sys, time, urllib.request, uno
from com.sun.star.beans import PropertyValue
r = uno.getComponentContext().ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', uno.getComponentContext())
ctx = r.resolve('uno:socket,host=localhost,port=2002;urp;StarOffice.ComponentContext')
desk = ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', ctx)
URL = uno.systemPathToFileUrl(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test.fodt'))
res = []; LOG = open('/tmp/test_responses.log', 'w')

def reload():
    comps = desk.getComponents().createEnumeration()
    while comps.hasMoreElements():
        try: comps.nextElement().close(True)
        except Exception: pass
    desk.loadComponentFromURL(URL, '_blank', 0, ())

def call(name, data=None):
    req = urllib.request.Request(f'http://127.0.0.1:8765/tools/{name}', json.dumps(data or {}).encode(), {'Content-Type': 'application/json'})
    out = json.loads(urllib.request.urlopen(req, timeout=30).read())
    LOG.write(f'{name} {data} -> {json.dumps(out, ensure_ascii=False)}\n'); LOG.flush()
    return out

def check(label, name, data=None, cond=lambda o: True):
    try:
        o = call(name, data)
        ok = o.get('success') is not False and 'error' not in o and cond(o)
        res.append((label, ok, '' if ok else json.dumps(o, ensure_ascii=False)[:300]))
        return o
    except Exception as e:
        res.append((label, False, f'{type(e).__name__}: {e}')); return {}

reload()
try: call('get_document_info_live')
except Exception:
    ctx.ServiceManager.createInstanceWithContext('org.mcp.libreoffice.MCPExtension', ctx).trigger('start_mcp_server'); time.sleep(2)
FULL = 'Einleitung\nDer Apfel ist rot.\nZweiter Absatz ohne das Wort.\nHier steht noch ein Apfel.\nDetails\nEin dritter Apfel liegt hier.\nFünfter Absatz mit Löschung.\nLetzter Absatz.'
P4 = FULL.index('Hier'); A = FULL.index('Apfel')

# --- Struktur
check('outline', 'get_document_outline_live', {}, lambda o: [(x['paragraph'], x['level'], x['text']) for x in o['outline']] == [(1, 1, 'Einleitung'), (5, 2, 'Details')])
check('paragraph', 'get_paragraph_live', {'n': 2}, lambda o: o['text'] == 'Der Apfel ist rot.')

o = call('get_paragraph_live', {'n': 99}); res.append(('paragraph 99 gives error', o.get('success') is False, json.dumps(o)))
check('range', 'get_paragraphs_range_live', {'start': 2, 'end': 4}, lambda o: [p['n'] for p in o['paragraphs']] == [2, 3, 4] and o['paragraphs'][2]['char_pos'] == P4)
check('count', 'get_paragraph_count_live', {}, lambda o: o['count'] == 8)
# --- Cursor
check('goto_paragraph', 'goto_paragraph_live', {'n': 4}, lambda o: o['char_pos'] == P4)
check('cursor position', 'get_cursor_position_live', {}, lambda o: o['char_pos'] == P4 and o['paragraph'] == 4)
check('goto_position', 'goto_position_live', {'char_pos': 15}, lambda o: o['paragraph'] == 2)
check('context', 'get_context_around_cursor_live', {'chars': 5}, lambda o: o['before'] == FULL[10:15] and o['after'] == FULL[15:20])
# --- Auswahl
check('select_paragraph', 'select_paragraph_live', {'n': 2}, lambda o: o['selected_text'] == 'Der Apfel ist rot.')
check('select_text_range', 'select_text_range_live', {'start': A, 'end': A + 5}, lambda o: o['selected_text'] == 'Apfel')
check('replace_selection', 'replace_selection_live', {'text': 'Birne'}, lambda o: o['old_text'] == 'Apfel')
check('  -> text replaced', 'get_paragraph_live', {'n': 2}, lambda o: o['text'] == 'Der Birne ist rot.')
check('select for delete', 'select_text_range_live', {'start': A, 'end': A + 6}, lambda o: o['selected_text'] == 'Birne ')
check('delete_selection', 'delete_selection_live', {}, lambda o: o['deleted_text'] == 'Birne ')
check('  -> text deleted', 'get_paragraph_live', {'n': 2}, lambda o: o['text'] == 'Der ist rot.')
# --- Suche
reload()
check('find', 'find_text_live', {'query': 'Apfel'}, lambda o: o['count'] == 3 and o['track_changes_active'] is False and [m['paragraph'] for m in o['matches']] == [2, 4, 6])
check('find in deletion skipped', 'find_text_live', {'query': 'Löschung'}, lambda o: o['count'] == 0)
check('set_track_changes on', 'set_track_changes_live', {'enabled': True, 'show': True}, lambda o: o['recording'] is True)
check('find_and_replace (tracked)', 'find_and_replace_live', {'old': 'Apfel', 'new': 'Birne'}, lambda o: o['replaced'] == 1 and o['track_changes_active'] is True)
check('  -> deleted Apfel skipped', 'find_text_live', {'query': 'Apfel'}, lambda o: o['count'] == 2 and o['track_changes_active'] is True)
check('find_and_replace_all', 'find_and_replace_all_live', {'old': 'Apfel', 'new': 'Birne'}, lambda o: o['replaced'] == 2)
check('  -> none left', 'find_text_live', {'query': 'Apfel'}, lambda o: o['count'] == 0)
check('  -> 3 Birne', 'find_text_live', {'query': 'Birne'}, lambda o: o['count'] == 3)
reload()
check('replace_all untracked', 'find_and_replace_all_live', {'old': 'Apfel', 'new': 'Birne'}, lambda o: o['replaced'] == 3 and o['track_changes_active'] is False)
# --- Änderungsverfolgung
reload()
check('tc status', 'get_track_changes_status_live', {}, lambda o: o['recording'] is False and o['pending_count'] == 1)
check('tc list', 'get_tracked_changes_live', {}, lambda o: o['count'] == 1 and o['changes'][0]['type'] == 'Delete' and o['changes'][0]['text'] == 'mit Löschung' and o['changes'][0]['paragraph'] == 7)
check('reject one', 'reject_tracked_change_live', {'index': 0}, lambda o: o['remaining'] == 0)
check('  -> text restored', 'get_paragraph_live', {'n': 7}, lambda o: o['text'] == 'Fünfter Absatz mit Löschung.')
reload()
check('accept one', 'accept_tracked_change_live', {'index': 0}, lambda o: o['remaining'] == 0)
check('  -> text removed', 'get_paragraph_live', {'n': 7}, lambda o: o['text'] == 'Fünfter Absatz .')
o = call('accept_tracked_change_live', {'index': 5}); res.append(('accept bad index gives error', o.get('success') is False, json.dumps(o)))
reload()
call('set_track_changes_live', {'enabled': True}); call('find_and_replace_live', {'old': 'rot', 'new': 'grün'})
check('tc 3 pending', 'get_track_changes_status_live', {}, lambda o: o['pending_count'] == 3 and o['recording'] is True)
check('accept second', 'accept_tracked_change_live', {'index': 1}, lambda o: o['remaining'] == 2)
check('accept_all', 'accept_all_changes_live', {}, lambda o: o['accepted'] == 2 and o['remaining'] == 0)
check('  -> result', 'get_text_content_live', {}, lambda o: 'grün' in o['content'] and 'rot' not in o['content'] and 'Löschung' not in o['content'])
reload()
call('set_track_changes_live', {'enabled': True}); call('find_and_replace_live', {'old': 'rot', 'new': 'grün'})
check('reject_all', 'reject_all_changes_live', {}, lambda o: o['rejected'] == 3 and o['remaining'] == 0)
check('  -> original text', 'get_text_content_live', {}, lambda o: o['content'] == FULL)
reload()
check('set_track_changes off/hide', 'set_track_changes_live', {'enabled': False, 'show': False}, lambda o: o['recording'] is False and o['showing'] is False)
check('  -> status hidden', 'get_track_changes_status_live', {}, lambda o: o['showing'] is False)
check('reject while hidden', 'reject_tracked_change_live', {'index': 0}, lambda o: o['remaining'] == 0)
check('  -> still hidden', 'get_track_changes_status_live', {}, lambda o: o['showing'] is False)
# --- bestehende 10
reload()
check('get_document_info', 'get_document_info_live')
check('list_open_documents', 'list_open_documents', {}, lambda o: o['count'] >= 1)
check('get_text_content', 'get_text_content_live', {}, lambda o: o['content'] == FULL)
call('goto_position_live', {'char_pos': 0})
check('insert_text', 'insert_text_live', {'text': 'X'})
call('select_paragraph_live', {'n': 2})
check('format_text', 'format_text_live', {'formatting': {'bold': True, 'italic': True, 'font_size': 14}})
check('  -> formatted', 'get_paragraph_live', {'n': 2})
check('add_comment', 'add_comment_live', {'text': 'Testkommentar', 'author': 'Claude'})
check('get_comments', 'get_comments_live', {}, lambda o: o['count'] == 1)
check('save_document', 'save_document_live', {'file_path': '/tmp/out.odt'})
check('export_document', 'export_document_live', {'export_format': 'pdf', 'file_path': '/tmp/out.pdf'})
check('create_document', 'create_document_live', {'doc_type': 'writer'})

fails = [x for x in res if not x[1]]
for label, ok, why in res:
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else ': ' + why))
print(f'== {len(res) - len(fails)}/{len(res)} PASS')
