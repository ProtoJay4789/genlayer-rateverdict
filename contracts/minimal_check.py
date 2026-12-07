# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""minimal_check — the smallest contract that must load if Studio itself is healthy.

Deploy this FIRST when another contract fails schema load. It has one state field, one write taking a
single `str`, one view returning `str`, and no model or web calls. If this loads and the bigger
contract does not, the fault is in the bigger contract's signature. If this also fails, the fault is
Studio, the wallet, or the dependency pin — not the contract.
"""
from genlayer import *


class MinimalCheck(gl.Contract):
    value: str

    def __init__(self) -> None:
        self.value = ""

    @gl.public.write
    def set_value(self, new_value: str) -> str:
        self.value = new_value
        return self.value

    @gl.public.view
    def get_value(self) -> str:
        return self.value
