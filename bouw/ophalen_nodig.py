#!/usr/bin/env python3
"""Beslist of een leesversie opnieuw bij de bron moet worden opgehaald.

Opnieuw ophalen als daarom gevraagd is (--ophalen, de wekelijkse controle), als er nog geen
opgehaalde teksten zijn, of als de configuratie van de wet is veranderd sinds de vorige keer
(een wet erbij, een handeling in "ook", een andere hoofdtekst). Anders bouwt de site met de
teksten die er al zijn: een push met alleen code hoeft de bron niet te raadplegen.
"""
import json, os

def nodig(cfg_pad, alle_map, forceren):
    reg = os.path.join(alle_map, "register.json")
    if forceren or not os.path.exists(reg):
        return True
    try:
        vorige = json.load(open(reg, encoding="utf-8")).get("config")
        return vorige != json.load(open(cfg_pad, encoding="utf-8"))
    except (OSError, ValueError):
        return True
