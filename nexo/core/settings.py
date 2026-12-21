import os

from gi.repository import GLib

GROUP = "nexo"


class Settings:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.path.join(GLib.get_user_config_dir(), "nexo", "nexo.conf")
        self.learn = True
        self.search_engine = "duckduckgo"
        self.disabled_sources: set[str] = set()
        self.noteplain = True
        self.translucent = False
        self.keep_query = True
        self._load()

    def _load(self) -> None:
        keyfile = GLib.KeyFile()
        try:
            keyfile.load_from_file(self.path, GLib.KeyFileFlags.NONE)
        except GLib.Error:
            return
        try:
            self.learn = keyfile.get_boolean(GROUP, "aprender")
        except GLib.Error:
            pass
        try:
            self.search_engine = keyfile.get_string(GROUP, "buscador")
        except GLib.Error:
            pass
        try:
            self.disabled_sources = set(keyfile.get_string_list(GROUP, "fontes-desativadas"))
        except GLib.Error:
            pass
        try:
            self.noteplain = keyfile.get_boolean(GROUP, "noteplain")
        except GLib.Error:
            pass
        try:
            self.translucent = keyfile.get_boolean(GROUP, "translucido")
        except GLib.Error:
            pass
        try:
            self.keep_query = keyfile.get_boolean(GROUP, "manter-busca")
        except GLib.Error:
            pass

    def save(self) -> None:
        keyfile = GLib.KeyFile()
        keyfile.set_boolean(GROUP, "aprender", self.learn)
        keyfile.set_string(GROUP, "buscador", self.search_engine)
        keyfile.set_string_list(GROUP, "fontes-desativadas", sorted(self.disabled_sources))
        keyfile.set_boolean(GROUP, "noteplain", self.noteplain)
        keyfile.set_boolean(GROUP, "translucido", self.translucent)
        keyfile.set_boolean(GROUP, "manter-busca", self.keep_query)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        keyfile.save_to_file(self.path)

    def source_enabled(self, provider_id: str) -> bool:
        return provider_id not in self.disabled_sources

    def set_source_enabled(self, provider_id: str, enabled: bool) -> None:
        if enabled:
            self.disabled_sources.discard(provider_id)
        else:
            self.disabled_sources.add(provider_id)
        self.save()
