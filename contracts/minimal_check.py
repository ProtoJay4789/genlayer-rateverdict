# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
"""minimal_check — the smallest contract that must load if Studio itself is healthy.

Deploy this FIRST when another contract fails schema load. It has one state field, one write taking a
single `str`, one view returning `str`, and no model, no web, no numbers. If this loads and a bigger
contract does not, the fault is in that contract. If this also fails, the fault is Studio, the wallet,
or the runner pin — not the contract body.

The pin above is the newest `py-genlayer` runner published on the GenVM registry
(https://sdk.genlayer.com/main/, runner v0.4.0). If a deploy fails with "could not load contract
schema" on EVERY file, this pin is the first thing to suspect after the wallet.
"""
from genlayer import *


class MinimalCheck(gl.Contract):
    value: str

    def __init__(self, value: str) -> None:
        self.value = value

    @gl.public.write
    def set_value(self, new_value: str) -> str:
        self.value = new_value
        return self.value

    @gl.public.view
    def get_value(self) -> str:
        return self.value
