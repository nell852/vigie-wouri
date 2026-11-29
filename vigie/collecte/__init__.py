"""M1 : module de collecte responsable, utilisé par tous les composants de la Vigie (Nell).

    from vigie.collecte import Client, ClientAsync, AccesInterdit
"""
from vigie.collecte.client import Client, ClientWouri
from vigie.collecte.client_async import ClientAsync
from vigie.collecte.politique import AccesInterdit, AttenteTropLongue, ErreurRobots, Politique

__all__ = ["Client", "ClientWouri", "ClientAsync", "Politique", "AccesInterdit", "AttenteTropLongue", "ErreurRobots"]
