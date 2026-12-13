"""Backup testavel do SQLite (Beta 139, 500#382 parcial).

Uso: python scripts/backup_sqlite.py origem.db destino.db

- Abre a origem somente-leitura e usa Connection.backup() (consistente
  mesmo com WAL/escritas concorrentes, sem copiar arquivo pela metade).
- Confere PRAGMA integrity_check no destino antes de publicar.
- Grava sidecar destino.db.sha256, permissao 0600, publicacao sem
  sobrescrever (os.link a partir de temporario mkstemp no destino:
  se o destino/sidecar aparecer no meio, falha em vez de apagar).
- Recusa sobrescrever destino ou sidecar existente: backup bom nunca
  e apagado por engano. Restore = copiar o arquivo de volta com o app
  parado e conferir o sha256 do sidecar. PostgreSQL: ver DEPLOY.md
  (pg_dump).
"""
import hashlib
import os
import sqlite3
import sys
import tempfile
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def backup(source: Path, dest: Path) -> str:
    sidecar = dest.with_name(dest.name + '.sha256')
    # Beta 141: sidecar existente tambem barra — publicar o backup e
    # so depois descobrir o sidecar sobrescrevia a prova do anterior.
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f'destino ja existe: {dest}')
    if sidecar.exists() or sidecar.is_symlink():
        raise FileExistsError(f'sidecar ja existe: {sidecar}')
    if not source.is_file():
        raise FileNotFoundError(f'origem nao encontrada: {source}')
    # Beta 141: temporario mkstemp no diretorio do destino (nome
    # imprevisivel, 0600, mesmo filesystem p/ o link ser atomico).
    fd, tmp_name = tempfile.mkstemp(
        dir=dest.parent, prefix=dest.name + '.', suffix='.tmp')
    os.close(fd)
    tmp = Path(tmp_name)
    sidecar_tmp = None
    try:
        # Beta 141: URI via as_uri() escapa ?, #, espacos etc. do
        # caminho (antes f'file:{source}?mode=ro' quebrava/enganava).
        src = sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)
        try:
            dst = sqlite3.connect(tmp)
            try:
                src.backup(dst)
                ok = dst.execute('PRAGMA integrity_check').fetchone()
                if not ok or ok[0] != 'ok':
                    raise RuntimeError(f'integrity_check falhou: {ok}')
            finally:
                dst.close()
        finally:
            src.close()
        digest = _sha256(tmp)
        os.chmod(tmp, 0o600)
        # Sidecar pronto antes de publicar qualquer um dos dois.
        fd, sidecar_tmp_name = tempfile.mkstemp(
            dir=dest.parent, prefix=sidecar.name + '.', suffix='.tmp')
        sidecar_tmp = Path(sidecar_tmp_name)
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(f'{digest}  {dest.name}\n')
        os.chmod(sidecar_tmp, 0o600)
        # Beta 141: publicar sem sobrescrever — os.link falha se o
        # destino/sidecar foi criado depois da conferencia inicial
        # (os.replace apagaria o arquivo alheio em silencio).
        os.link(tmp, dest)
        try:
            os.link(sidecar_tmp, sidecar)
        except BaseException:
            # Sem sidecar nao ha backup confiavel: desfaz so o que
            # este processo publicou (mesmo inode do temporario).
            try:
                if os.path.samefile(tmp, dest):
                    dest.unlink()
            except OSError:
                pass
            raise
        return digest
    finally:
        tmp.unlink(missing_ok=True)
        if sidecar_tmp is not None:
            sidecar_tmp.unlink(missing_ok=True)
        # destino publicado fica; temporarios saem sempre


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        digest = backup(Path(argv[0]), Path(argv[1]))
    except (OSError, RuntimeError, sqlite3.Error) as exc:
        print(f'backup falhou: {exc}', file=sys.stderr)
        return 1
    print(f'backup ok: {argv[1]} sha256={digest}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
