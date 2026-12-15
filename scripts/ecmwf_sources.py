"""ECMWF Open Data mit Ausweichquellen.

data.ecmwf.int drosselt Anfragen von geteilten Cloud-Adressen: Im Dezember 2026 antwortete das Portal den
GitHub-Runnern stundenlang mit HTTP 429, und der Client wartete bis zu 500 × 120 s – die Strato-Höhe brach
deshalb täglich nach 270 Minuten ohne einen einzigen Vorhersagetag ab. ECMWF spiegelt dieselben Dateien auf
Google Cloud und AWS. Google zuerst: Im ersten Lauf nach der Umstellung (15.12.2026) antwortete AWS schon auf die
erste Anfrage mit HTTP 503, Google lieferte alle 16 Vorhersagetage in 20 Minuten. Google erhält die ENS-Dateien
etwa 40 Minuten nach dem Portal, AWS etwa 6 Minuten danach. Das Portal wird nur noch zuletzt gefragt; jede Quelle
bekommt nur wenige kurze Wiederholungen.

``FallbackClient`` hat dieselben Methoden ``retrieve`` und ``latest`` wie ``ecmwf.opendata.Client``.
"""
from __future__ import annotations

from typing import Any, Callable

SOURCES = ("google", "aws", "ecmwf")


class FallbackClient:
    def __init__(self, sources=SOURCES, factory: Callable[[str], Any] | None = None, **client_kwargs):
        options = {"model": "ifs", "resol": "0p25", "maximum_retries": 3, "retry_after": 15}
        options.update(client_kwargs)
        if factory is None:
            from ecmwf.opendata import Client

            def factory(source):
                return Client(source=source, **options)

        self._factory = factory
        self._clients: dict[str, Any] = {}
        self.order = list(sources)
        self.last_source: str | None = None

    def _client(self, source: str):
        if source not in self._clients:
            self._clients[source] = self._factory(source)
        return self._clients[source]

    def _call(self, method: str, *args, **kwargs):
        errors = []
        for source in list(self.order):
            try:
                result = getattr(self._client(source), method)(*args, **kwargs)
            except Exception as exc:  # jede Quelle kann anders scheitern (HTTP, Zeitüberschreitung, fehlende Datei)
                message = f"{type(exc).__name__}: {str(exc)[:160]}"
                errors.append(f"{source}: {message}")
                print(f"ECMWF-Quelle {source} fehlgeschlagen ({method}): {message}", flush=True)
                continue
            if source != self.order[0]:
                # Eine funktionierende Quelle zuerst behalten, solange sie liefert.
                self.order.remove(source)
                self.order.insert(0, source)
                print(f"ECMWF-Quelle gewechselt: {source}", flush=True)
            self.last_source = source
            return result
        raise RuntimeError("Alle ECMWF-Quellen fehlgeschlagen – " + " | ".join(errors))

    def retrieve(self, *args, **kwargs):
        return self._call("retrieve", *args, **kwargs)

    def latest(self, *args, **kwargs):
        return self._call("latest", *args, **kwargs)
