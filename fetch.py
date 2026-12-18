"""augsep_carparts の過去投稿（本文・画像・反応）を全件取得して data/ に保存する。投稿はしない。"""
import json, os, time, urllib.parse, urllib.request
HOST, VER = 'graph.facebook.com', 'v23.0'
TOKEN = os.environ['IG_ACCESS_TOKEN']

def get(path, params=None, raw_url=None):
    url = raw_url or f'https://{HOST}/{VER}/{path}?' + urllib.parse.urlencode(dict(params or {}, access_token=TOKEN))
    for i in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode()
            if e.code >= 500 and i < 2: time.sleep(5); continue
            return {'error': body}

dbg = get('debug_token', {'input_token': TOKEN}).get('data', {})
exp = dbg.get('expires_at')
print('合鍵の有効期限:', '期限なし' if exp == 0 else (time.strftime('%Y-%m-%d', time.gmtime(exp)) if exp else f'確認できず {dbg}'))
if os.environ.get('CHECK_ONLY') == '1': raise SystemExit(0)
pages = get('me/accounts', {'fields': 'name,instagram_business_account'}).get('data', [])
ig = [(p['name'], p['instagram_business_account']['id']) for p in pages if p.get('instagram_business_account')]
if len(ig) != 1: raise SystemExit(f'InstagramアカウントIDを特定できません: {ig} / {pages}')
IGID = ig[0][1]
acct = get(IGID, {'fields': 'username,name,biography,website,followers_count,follows_count,media_count'})
print('アカウント:', acct)

fields = 'id,caption,media_type,media_product_type,media_url,thumbnail_url,permalink,timestamp,like_count,comments_count,children{media_type,media_url,thumbnail_url}'
posts, res = [], get(f'{IGID}/media', {'fields': fields, 'limit': 50})
while True:
    if 'error' in res: raise SystemExit('取得エラー: ' + res['error'])
    posts += res.get('data', [])
    nxt = res.get('paging', {}).get('next')
    if not nxt: break
    res = get(None, raw_url=nxt)
print('投稿数:', len(posts))

def dl(url, path):
    if not url or os.path.exists(path): return
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(path, 'wb') as f: f.write(r.read())
    except Exception as e: print('画像取得失敗', path, e)

for p in posts:
    # 反応データ（取得できる指標だけ）
    ins = {}
    for m in ['reach', 'saved', 'shares', 'total_interactions', 'views']:
        r = get(f"{p['id']}/insights", {'metric': m})
        if 'data' in r and r['data']: ins[m] = r['data'][0].get('values', [{}])[0].get('value')
    p['insights'] = ins
    d = f"data/media/{p['id']}"; os.makedirs(d, exist_ok=True)
    items = p.get('children', {}).get('data') or [p]
    files = []
    for n, c in enumerate(items, 1):
        url = c.get('thumbnail_url') if c.get('media_type') == 'VIDEO' else c.get('media_url')
        fn = f'{d}/{n:02d}.jpg'; dl(url, fn); files.append(fn)
    p['files'] = files

json.dump({'account': acct, 'fetched_at': time.strftime('%Y-%m-%d %H:%M'), 'posts': posts},
          open('data/posts.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('保存完了: data/posts.json と data/media/')
