"""
Run this once to find the exact symbol Delta India uses for the SOL
contract you want to trade (spot / perpetual futures / a dated future all
have different symbols).

Usage: python find_symbol.py
"""
from delta_client import DeltaClient

if __name__ == "__main__":
    client = DeltaClient()
    matches = client.find_symbols_containing("SOL")
    print("Symbols containing 'SOL':")
    for s in matches:
        print(" -", s)
    print("\nCopy the correct one into config.py -> SYMBOL")
