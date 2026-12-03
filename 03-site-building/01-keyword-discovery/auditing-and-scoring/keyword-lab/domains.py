"""Optional public registry lookups and separately sourced page observations."""
import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

BOOTSTRAP = 'https://data.iana.org/rdap/dns.json'


@lru_cache(maxsize=1)
def registries():
    with urlopen(BOOTSTRAP, timeout=10) as stream:
        services = json.load(stream)['services']
    return {tld: url for tlds, urls in services
            for url in urls[:1] if url.startswith('https://') for tld in tlds}


@lru_cache(maxsize=1024)
def rdap(domain):
    result = {'domain': domain, 'status': None, 'registered': None, 'ref': None,
              'checked': datetime.now(timezone.utc).isoformat()}
    try:
        registry = registries().get(domain.rsplit('.', 1)[-1])
        if not registry:
            result['error'] = 'IANA 无对应 HTTPS 注册局'
            return result
        result['ref'] = registry.rstrip('/') + '/domain/' + domain
        with urlopen(result['ref'], timeout=10) as stream:
            data = json.load(stream)
        if data.get('ldhName', '').lower().rstrip('.') == domain:
            result['status'] = '已注册'
            dates = {evt['eventDate'] for evt in data.get('events', [])
                     if evt.get('eventAction') == 'registration' and evt.get('eventDate')}
            if len(dates) == 1:
                try:
                    result['registered'] = datetime.fromisoformat(next(iter(dates))).isoformat()
                except ValueError:
                    pass
        else:
            result['error'] = '注册局域名标识不匹配'
    except HTTPError as exc:
        result['error'] = f'HTTP {exc.code}'
        if exc.code == 404 and result['ref']:
            result['status'] = '注册局未找到'
    except (URLError, OSError, ValueError, KeyError) as exc:
        result['error'] = type(exc).__name__
    return result


def enrich(review, suffixes, lookup):
    for item in review['organic']:
        host = urlsplit(item['url']).hostname
        if lookup:
            import tldextract
            domain = tldextract.TLDExtract(suffix_list_urls=())(host).top_domain_under_public_suffix
            if domain:
                item['domain_registration'] = rdap(domain)
        if not item.get('page_first_seen_ref'):
            item.pop('page_first_seen', None)
    stem = re.sub(r'[^a-z0-9]', '', review['keyword'])
    review['exact_domains'] = [
        (rdap(stem + '.' + suffix) if lookup else
         {'domain': stem + '.' + suffix, 'status': None, 'registered': None})
        for suffix in suffixes if re.fullmatch(r'[a-z0-9 -]+', review['keyword'])
        and 0 < len(stem) <= 63 and re.fullmatch(r'[a-z]{2,24}', suffix)
    ]
