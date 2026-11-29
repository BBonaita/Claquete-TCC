"""Modelo de recomendação individual.

Previsão da nota do usuário u para o filme i:

    nota(u, i) = média + viés_u + viés_i + p_u · q_i

- média, viés_u e viés_i formam o "baseline": a nota média da base, o quanto
  o usuário costuma dar notas acima/abaixo da média e o quanto o filme costuma
  receber notas acima/abaixo da média.
- p_u e q_i são vetores de fatores latentes aprendidos por fatoração de
  matrizes com mínimos quadrados alternados (ALS) e regularização ponderada
  (ALS-WR, Zhou et al., 2008).

Uma pessoa nova (que avaliou filmes só no aplicativo) entra no modelo sem
retreino: com os vetores q_i fixos, o vetor p_u dela é a solução de uma
regressão ridge sobre as notas que ela deu ("fold-in").
"""

from __future__ import annotations

import numpy as np
import pandas as pd

NOTA_MIN, NOTA_MAX = 0.5, 5.0


class ModeloFatoracao:
    def __init__(self, n_fatores: int = 20, reg: float = 0.08, reg_vies: float = 5.0, n_iter: int = 12, semente: int = 42):
        self.n_fatores = n_fatores
        self.reg = reg
        self.reg_vies = reg_vies
        self.n_iter = n_iter
        self.semente = semente

    # ------------------------------------------------------------------ treino
    def treinar(self, avaliacoes: pd.DataFrame) -> "ModeloFatoracao":
        """Treina com um DataFrame de colunas userId, movieId, rating."""
        self.usuarios = np.sort(avaliacoes["userId"].unique())
        self.itens = np.sort(avaliacoes["movieId"].unique())
        self.idx_usuario = {int(u): k for k, u in enumerate(self.usuarios)}
        self.idx_item = {int(m): k for k, m in enumerate(self.itens)}

        u = avaliacoes["userId"].map(self.idx_usuario).to_numpy()
        i = avaliacoes["movieId"].map(self.idx_item).to_numpy()
        r = avaliacoes["rating"].to_numpy(dtype=float)
        nu, ni = len(self.usuarios), len(self.itens)

        # Baseline com vieses regularizados
        self.media = r.mean()
        n_i = np.bincount(i, minlength=ni)
        self.vies_item = np.bincount(i, weights=r - self.media, minlength=ni) / (self.reg_vies + n_i)
        n_u = np.bincount(u, minlength=nu)
        self.vies_usuario = np.bincount(u, weights=r - self.media - self.vies_item[i], minlength=nu) / (self.reg_vies + n_u)
        residuo = r - self.media - self.vies_usuario[u] - self.vies_item[i]

        # Agrupa as avaliações por usuário e por item (para o ALS)
        por_usuario = _agrupar(u, i, residuo, nu)
        por_item = _agrupar(i, u, residuo, ni)

        rng = np.random.default_rng(self.semente)
        k = self.n_fatores
        self.P = rng.normal(0, 0.1, (nu, k))
        self.Q = rng.normal(0, 0.1, (ni, k))
        identidade = np.eye(k)
        for _ in range(self.n_iter):
            for uu, (itens_u, res_u) in enumerate(por_usuario):
                self.P[uu] = _resolver_ridge(self.Q[itens_u], res_u, self.reg, identidade)
            for ii, (usuarios_i, res_i) in enumerate(por_item):
                self.Q[ii] = _resolver_ridge(self.P[usuarios_i], res_i, self.reg, identidade)
        return self

    # --------------------------------------------------------------- previsão
    def prever_usuario(self, user_id: int) -> np.ndarray:
        """Notas previstas de um usuário da base para todos os itens (na ordem de self.itens)."""
        uu = self.idx_usuario[int(user_id)]
        return self._limitar(self.media + self.vies_usuario[uu] + self.vies_item + self.Q @ self.P[uu])

    def prever_pessoa_nova(self, avaliacoes: dict[int, float]) -> np.ndarray:
        """Notas previstas para quem avaliou filmes só no aplicativo (fold-in)."""
        vies_u, p_u = self.dobrar(avaliacoes)
        return self._limitar(self.media + vies_u + self.vies_item + self.Q @ p_u)

    def dobrar(self, avaliacoes: dict[int, float]) -> tuple[float, np.ndarray]:
        conhecidos = [(self.idx_item[int(m)], float(r)) for m, r in avaliacoes.items() if int(m) in self.idx_item]
        if not conhecidos:
            return 0.0, np.zeros(self.n_fatores)
        itens = np.array([c[0] for c in conhecidos])
        notas = np.array([c[1] for c in conhecidos])
        vies_u = float((notas - self.media - self.vies_item[itens]).sum() / (self.reg_vies + len(itens)))
        residuo = notas - self.media - vies_u - self.vies_item[itens]
        p_u = _resolver_ridge(self.Q[itens], residuo, self.reg, np.eye(self.n_fatores))
        return vies_u, p_u

    def prever_pares(self, avaliacoes: pd.DataFrame) -> np.ndarray:
        """Prevê as notas de pares (userId, movieId); pares desconhecidos caem no baseline."""
        saida = np.empty(len(avaliacoes))
        for k, (u, m) in enumerate(zip(avaliacoes["userId"], avaliacoes["movieId"])):
            uu = self.idx_usuario.get(int(u))
            ii = self.idx_item.get(int(m))
            nota = self.media
            if uu is not None:
                nota += self.vies_usuario[uu]
            if ii is not None:
                nota += self.vies_item[ii]
            if uu is not None and ii is not None:
                nota += self.P[uu] @ self.Q[ii]
            saida[k] = nota
        return self._limitar(saida)

    def rmse(self, avaliacoes: pd.DataFrame) -> float:
        erro = self.prever_pares(avaliacoes) - avaliacoes["rating"].to_numpy()
        return float(np.sqrt(np.mean(erro**2)))

    @staticmethod
    def _limitar(notas: np.ndarray) -> np.ndarray:
        return np.clip(notas, NOTA_MIN, NOTA_MAX)


def _agrupar(chave: np.ndarray, outro: np.ndarray, valor: np.ndarray, n: int) -> list[tuple[np.ndarray, np.ndarray]]:
    ordem = np.argsort(chave, kind="stable")
    limites = np.cumsum(np.bincount(chave, minlength=n))[:-1]
    return list(zip(np.split(outro[ordem], limites), np.split(valor[ordem], limites)))


def _resolver_ridge(X: np.ndarray, y: np.ndarray, reg: float, identidade: np.ndarray) -> np.ndarray:
    if len(y) == 0:
        return np.zeros(identidade.shape[0])
    A = X.T @ X + reg * len(y) * identidade
    return np.linalg.solve(A, X.T @ y)
