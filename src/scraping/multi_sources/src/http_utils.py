"""Client HTTP poli : retries, delai aleatoire, robots.txt, cache disque (mode offline possible)."""
import hashlib, logging, random, time
import urllib.robotparser as robotparser
from urllib.parse import urlparse
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from . import config

log = logging.getLogger("http")


class Fetcher:
    def __init__(self, offline: bool = False, respect_robots: bool = True):
        self.offline, self.respect_robots = offline, respect_robots
        config.HTML_CACHE.mkdir(parents=True, exist_ok=True)
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": config.USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5"})
        retry = Retry(total=config.MAX_RETRIES, backoff_factor=1.5, status_forcelist=(429, 500, 502, 503, 504))
        self.s.mount("https://", HTTPAdapter(max_retries=retry))
        self.s.mount("http://", HTTPAdapter(max_retries=retry))
        self._robots = {}

    def _allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        host = "{0.scheme}://{0.netloc}".format(urlparse(url))
        if host not in self._robots:
            rp = robotparser.RobotFileParser(host + "/robots.txt")
            try:
                resp = self.s.get(host + "/robots.txt", timeout=config.TIMEOUT)
                rp.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except requests.RequestException:
                rp.parse([])
            self._robots[host] = rp
        return self._robots[host].can_fetch(config.USER_AGENT, url)

    def get(self, url: str, params: dict | None = None) -> str | None:
        key = hashlib.sha1((url + str(sorted((params or {}).items()))).encode()).hexdigest()
        path = config.HTML_CACHE / f"{key}.html"
        if path.exists():
            return path.read_text(encoding="utf-8", errors="ignore")
        if self.offline:
            return None
        if not self._allowed(url):
            log.warning("robots.txt interdit : %s", url)
            return None
        time.sleep(random.uniform(*config.DELAY_RANGE))
        try:
            r = self.s.get(url, params=params, timeout=config.TIMEOUT)
            if r.status_code != 200:
                log.warning("HTTP %s : %s", r.status_code, url)
                return None
            r.encoding = r.apparent_encoding if r.encoding in (None, "ISO-8859-1") else r.encoding
            path.write_text(r.text, encoding="utf-8")
            return r.text
        except requests.RequestException as e:
            log.warning("Echec %s : %s", url, e)
            return None
