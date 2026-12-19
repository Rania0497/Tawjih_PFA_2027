# app/services/securite.py
# Chiffrement des mots de passe avec scrypt (bibliothèque standard de Python).
# On ne stocke jamais le mot de passe, seulement son empreinte salée.

import hashlib
import hmac
import os

# Réglages scrypt : assez lents pour décourager les attaques, rapides pour un humain
N, R, P, LONGUEUR = 2**14, 8, 1, 64


def chiffrer_mot_de_passe(mot_de_passe: str) -> str:
    """Renvoie 'scrypt$sel$empreinte'. Le sel aléatoire rend chaque empreinte unique."""
    sel = os.urandom(16)
    empreinte = hashlib.scrypt(mot_de_passe.encode(), salt=sel, n=N, r=R, p=P, dklen=LONGUEUR)
    return f"scrypt${sel.hex()}${empreinte.hex()}"


def verifier_mot_de_passe(mot_de_passe: str, stocke: str) -> bool:
    """Recalcule l'empreinte avec le même sel et compare."""
    try:
        _, sel_hex, empreinte_hex = stocke.split("$")
    except ValueError:
        return False
    calcul = hashlib.scrypt(mot_de_passe.encode(), salt=bytes.fromhex(sel_hex),
                            n=N, r=R, p=P, dklen=LONGUEUR)
    # compare_digest compare en temps constant (évite de deviner par le temps de réponse)
    return hmac.compare_digest(calcul.hex(), empreinte_hex)
