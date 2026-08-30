"""
Simple BEP20 USDT Wallet
Developed By Ayamil Coders

Two tabs:
  - Balance : shows BNB (gas) + USDT (BEP20) balance for the wallet below
  - Send    : send USDT (or BNB) to any address

No login, no API, no encryption — wallet key + address are hardcoded
below. Edit these two values before building.
"""

import threading
import tkinter as tk
from tkinter import ttk, messagebox

# ══════════════════════════════════════════════════════════════════════
#  >>> EDIT THESE BEFORE BUILDING <<<
# ══════════════════════════════════════════════════════════════════════
PRIVATE_KEY   = "b215e9ebec7c708e9c901c3a1a878b9d541f27cd2905f5565775f8d818bdedfa"      # never share this file once filled in
FROM_ADDRESS  = "0x402A12c93E9a17B9395E22F998b6e2881B426413"
# ══════════════════════════════════════════════════════════════════════

APP_TITLE   = "USDT Wallet"
APP_VERSION = "1.0.0"
APP_CREDIT  = "Developed By Ayamil Coders"

# ── BSC network config ──────────────────────────────────────────────
CHAIN_ID    = 56
RPCS = [
    "https://bsc-dataseed.binance.org/",
    "https://bsc-dataseed1.binance.org/",
    "https://bsc-rpc.publicnode.com",
    "https://rpc.ankr.com/bsc",
]
USDT_CONTRACT = "0x55d398326f99059fF775485246999027B3197955"  # BEP20 USDT
USDT_DECIMALS = 18
EXPLORER_TX   = "https://bscscan.com/tx/"
EXPLORER_ADDR = "https://bscscan.com/address/"

ERC20_ABI = [
    {"constant": True, "inputs": [], "name": "decimals",
     "outputs": [{"name": "", "type": "uint8"}], "type": "function"},
    {"constant": True, "inputs": [{"name": "_owner", "type": "address"}], "name": "balanceOf",
     "outputs": [{"name": "balance", "type": "uint256"}], "type": "function"},
    {"constant": False, "inputs": [{"name": "_to", "type": "address"}, {"name": "_value", "type": "uint256"}],
     "name": "transfer", "outputs": [{"name": "", "type": "bool"}], "type": "function"},
]

C = {
    "bg": "#F0F4FF", "card": "#FFFFFF", "hdr_bg": "#1E3A8A", "hdr_fg": "#FFFFFF",
    "accent": "#3B82F6", "success": "#16A34A", "danger": "#DC2626",
    "text": "#1E293B", "text_dim": "#64748B", "border": "#CBD5E1",
}


class ChainError(Exception):
    pass


class Chain:
    """Thin wrapper around web3, connecting on first use (deferred import
    so the app opens instantly)."""

    def __init__(self):
        self.w3 = None

    def _connect(self):
        if self.w3 is not None:
            return
        from web3 import Web3
        last_err = None
        for rpc in RPCS:
            try:
                w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 20}))
                try:
                    from web3.middleware import geth_poa_middleware
                    w3.middleware_onion.inject(geth_poa_middleware, layer=0)
                except Exception:
                    pass
                if w3.is_connected():
                    self.w3 = w3
                    self.Web3 = Web3
                    return
            except Exception as e:
                last_err = e
        raise ChainError(f"Could not connect to any BSC RPC. Last error: {last_err}")

    def cs(self, addr: str) -> str:
        self._connect()
        try:
            return self.Web3.to_checksum_address(addr.strip())
        except Exception:
            raise ChainError(f"Invalid address: {addr}")

    def bnb_balance(self, address: str) -> float:
        self._connect()
        return float(self.w3.from_wei(self.w3.eth.get_balance(self.cs(address)), "ether"))

    def usdt_balance(self, address: str) -> float:
        self._connect()
        c = self.w3.eth.contract(address=self.cs(USDT_CONTRACT), abi=ERC20_ABI)
        return c.functions.balanceOf(self.cs(address)).call() / (10 ** USDT_DECIMALS)

    def send_usdt(self, to_addr: str, amount: float) -> str:
        self._connect()
        from eth_account import Account
        from_cs = self.cs(FROM_ADDRESS)
        to_cs = self.cs(to_addr)
        acct = Account.from_key(PRIVATE_KEY)
        if acct.address.lower() != from_cs.lower():
            raise ChainError("Private key does not match FROM_ADDRESS.")
        units = int(round(amount * (10 ** USDT_DECIMALS)))
        if units <= 0:
            raise ChainError("Amount too small / rounds to zero.")
        bal = self.usdt_balance(from_cs)
        if bal < amount:
            raise ChainError(f"Insufficient USDT: have {bal:.6f}, need {amount:.6f}.")
        gas_bal = self.bnb_balance(from_cs)
        if gas_bal < 0.0008:
            raise ChainError(f"Low BNB for gas: {gas_bal:.6f} BNB.")
        contract = self.w3.eth.contract(address=self.cs(USDT_CONTRACT), abi=ERC20_ABI)
        nonce = self.w3.eth.get_transaction_count(from_cs, "pending")
        try:
            gas_price = self.w3.eth.gas_price
        except Exception:
            gas_price = self.w3.to_wei(3, "gwei")
        tx = contract.functions.transfer(to_cs, units).build_transaction({
            "chainId": CHAIN_ID, "gas": 200_000, "gasPrice": gas_price,
            "nonce": nonce, "from": from_cs,
        })
        try:
            est = self.w3.eth.estimate_gas(tx)
            tx["gas"] = int(est * 1.3)
        except Exception:
            pass
        signed = acct.sign_transaction(tx)
        raw = getattr(signed, "rawTransaction", None) or getattr(signed, "raw_transaction")
        return self.w3.to_hex(self.w3.eth.send_raw_transaction(raw))

    def send_bnb(self, to_addr: str, amount: float) -> str:
        self._connect()
        from eth_account import Account
        from_cs = self.cs(FROM_ADDRESS)
        to_cs = self.cs(to_addr)
        acct = Account.from_key(PRIVATE_KEY)
        if acct.address.lower() != from_cs.lower():
            raise ChainError("Private key does not match FROM_ADDRESS.")
        bal = self.bnb_balance(from_cs)
        if bal < amount:
            raise ChainError(f"Insufficient BNB: have {bal:.6f}, need {amount:.6f}.")
        nonce = self.w3.eth.get_transaction_count(from_cs, "pending")
        try:
            gas_price = self.w3.eth.gas_price
        except Exception:
            gas_price = self.w3.to_wei(3, "gwei")
        tx = {
            "chainId": CHAIN_ID, "to": to_cs,
            "value": self.w3.to_wei(amount, "ether"),
            "gas": 21_000, "gasPrice": gas_price, "nonce": nonce, "from": from_cs,
        }
        signed = acct.sign_transaction(tx)
        raw = getattr(signed, "rawTransaction", None) or getattr(signed, "raw_transaction")
        return self.w3.to_hex(self.w3.eth.send_raw_transaction(raw))


def fmt(n, places=6):
    try:
        return f"{float(n):,.{places}f}"
    except Exception:
        return str(n)


class App:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_TITLE}  v{APP_VERSION}  —  {APP_CREDIT}")
        self.root.geometry("560x420")
        self.root.minsize(480, 380)
        self.root.configure(bg=C["bg"])
        self.chain = Chain()

        self._apply_style()
        self._build_ui()
        self.refresh_balance()

    def _apply_style(self):
        s = ttk.Style()
        try:
            if "clam" in s.theme_names():
                s.theme_use("clam")
        except Exception:
            pass
        s.configure(".", background=C["bg"], foreground=C["text"], font=("Segoe UI", 10))
        s.configure("TNotebook", background=C["bg"])
        s.configure("TNotebook.Tab", padding=[16, 8], font=("Segoe UI", 10, "bold"))
        s.configure("TButton", padding=[10, 6], font=("Segoe UI", 10))
        s.configure("Accent.TButton", background=C["accent"], foreground="#fff", font=("Segoe UI", 10, "bold"))
        s.configure("Success.TButton", background=C["success"], foreground="#fff", font=("Segoe UI", 10, "bold"))

    def _build_ui(self):
        hdr = tk.Frame(self.root, bg=C["hdr_bg"], pady=10)
        hdr.pack(fill="x")
        tk.Label(hdr, text=APP_TITLE, font=("Segoe UI", 13, "bold"),
                 bg=C["hdr_bg"], fg="#fff").pack(side="left", padx=14)
        tk.Label(hdr, text=APP_CREDIT, font=("Segoe UI", 8),
                 bg=C["hdr_bg"], fg="#93C5FD").pack(side="right", padx=14)

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True)
        self.tab_balance = ttk.Frame(nb)
        self.tab_send = ttk.Frame(nb)
        nb.add(self.tab_balance, text="  💰 Balance  ")
        nb.add(self.tab_send, text="  📤 Send  ")

        self._build_balance_tab()
        self._build_send_tab()

    # ── Balance tab ──────────────────────────────────────────────────
    def _build_balance_tab(self):
        p = self.tab_balance
        card = tk.Frame(p, bg=C["card"], highlightbackground=C["border"],
                         highlightthickness=1, padx=20, pady=20)
        card.pack(fill="x", padx=20, pady=20)

        tk.Label(card, text="Wallet Address", font=("Segoe UI", 9, "bold"),
                 bg=C["card"], fg=C["text_dim"]).pack(anchor="w")
        addr_lbl = tk.Label(card, text=FROM_ADDRESS, font=("Consolas", 9),
                             bg=C["card"], fg=C["accent"], cursor="hand2")
        addr_lbl.pack(anchor="w", pady=(0, 14))
        addr_lbl.bind("<Button-1>", lambda e: __import__("webbrowser").open(EXPLORER_ADDR + FROM_ADDRESS))

        tk.Label(card, text="USDT (BEP20) Balance", font=("Segoe UI", 9, "bold"),
                 bg=C["card"], fg=C["text_dim"]).pack(anchor="w")
        self.usdt_lbl = tk.Label(card, text="—", font=("Segoe UI", 26, "bold"),
                                  bg=C["card"], fg=C["success"])
        self.usdt_lbl.pack(anchor="w")

        self.bnb_lbl = tk.Label(card, text="BNB (gas): —", font=("Segoe UI", 9),
                                 bg=C["card"], fg=C["text_dim"])
        self.bnb_lbl.pack(anchor="w", pady=(10, 0))

        btn_row = tk.Frame(p, bg=C["bg"])
        btn_row.pack(fill="x", padx=20)
        ttk.Button(btn_row, text="⟳ Refresh", style="Accent.TButton",
                   command=self.refresh_balance).pack(side="left")
        self.bal_status = tk.Label(btn_row, text="", font=("Segoe UI", 8),
                                    bg=C["bg"], fg=C["text_dim"])
        self.bal_status.pack(side="left", padx=12)

    def refresh_balance(self):
        self.bal_status.config(text="Refreshing…")

        def work():
            usdt = self.chain.usdt_balance(FROM_ADDRESS)
            bnb = self.chain.bnb_balance(FROM_ADDRESS)
            return usdt, bnb

        def done():
            try:
                usdt, bnb = work()
                self.usdt_lbl.config(text=f"{fmt(usdt, 4)} USDT")
                self.bnb_lbl.config(text=f"BNB (gas): {fmt(bnb, 6)}")
                self.bal_status.config(text="Updated.")
            except Exception as e:
                self.bal_status.config(text=f"Error: {e}")

        threading.Thread(target=done, daemon=True).start()

    # ── Send tab ─────────────────────────────────────────────────────
    def _build_send_tab(self):
        p = self.tab_send
        card = tk.Frame(p, bg=C["card"], highlightbackground=C["border"],
                         highlightthickness=1, padx=20, pady=20)
        card.pack(fill="x", padx=20, pady=20)

        ttk.Label(card, text="Send").grid(row=0, column=0, sticky="w")
        self.var_asset = tk.StringVar(value="USDT")
        asset_row = tk.Frame(card, bg=C["card"])
        asset_row.grid(row=0, column=1, sticky="w", padx=8)
        ttk.Radiobutton(asset_row, text="USDT (BEP20)", variable=self.var_asset, value="USDT").pack(side="left")
        ttk.Radiobutton(asset_row, text="BNB (gas)", variable=self.var_asset, value="BNB").pack(side="left", padx=8)

        ttk.Label(card, text="To Address").grid(row=1, column=0, sticky="w", pady=(12, 3))
        self.var_to = tk.StringVar()
        ttk.Entry(card, textvariable=self.var_to, width=46).grid(row=1, column=1, sticky="ew", padx=8, pady=(12, 3))

        ttk.Label(card, text="Amount").grid(row=2, column=0, sticky="w", pady=3)
        self.var_amount = tk.StringVar()
        ttk.Entry(card, textvariable=self.var_amount, width=20).grid(row=2, column=1, sticky="w", padx=8, pady=3)

        self.send_btn = ttk.Button(card, text="🚀 Send", style="Success.TButton", command=self._on_send)
        self.send_btn.grid(row=3, column=1, sticky="w", padx=8, pady=14)

        self.send_status = tk.Label(p, text="", font=("Segoe UI", 9), bg=C["bg"],
                                     fg=C["text_dim"], wraplength=500, justify="left")
        self.send_status.pack(fill="x", padx=20)

    def _on_send(self):
        to_addr = self.var_to.get().strip()
        try:
            amount = float(self.var_amount.get().strip())
        except ValueError:
            messagebox.showwarning("Invalid amount", "Enter a valid numeric amount.")
            return
        if amount <= 0:
            messagebox.showwarning("Invalid amount", "Amount must be greater than zero.")
            return
        if not to_addr.startswith("0x") or len(to_addr) != 42:
            messagebox.showwarning("Invalid address", "Enter a valid 0x… BSC address.")
            return

        asset = self.var_asset.get()
        if not messagebox.askyesno(
            "Confirm Send",
            f"Send {fmt(amount)} {asset} to:\n\n{to_addr}\n\nThis cannot be undone. Continue?",
            icon="warning",
        ):
            return

        self.send_btn.config(state="disabled")
        self.send_status.config(text="Sending… please wait.", fg=C["text_dim"])

        def work():
            if asset == "USDT":
                return self.chain.send_usdt(to_addr, amount)
            return self.chain.send_bnb(to_addr, amount)

        def run():
            try:
                tx_hash = work()
                url = EXPLORER_TX + tx_hash
                self.root.after(0, lambda: self._send_done(True, f"✅ Sent! TX: {tx_hash}", url))
            except Exception as e:
                self.root.after(0, lambda: self._send_done(False, f"❌ Failed: {e}", ""))

        threading.Thread(target=run, daemon=True).start()

    def _send_done(self, ok, msg, url):
        self.send_btn.config(state="normal")
        self.send_status.config(text=msg, fg=C["success"] if ok else C["danger"])
        if ok:
            self.refresh_balance()
            if url:
                import webbrowser
                webbrowser.open(url)


def main():
    if "YOUR_PRIVATE_KEY_HERE" in PRIVATE_KEY or "YOUR_WALLET_ADDRESS_HERE" in FROM_ADDRESS:
        import tkinter.messagebox as mb
        root = tk.Tk(); root.withdraw()
        mb.showerror("Not configured",
                      "Edit PRIVATE_KEY and FROM_ADDRESS at the top of wallet.py before running.")
        return
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
