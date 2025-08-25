# ultrafast_wallet_gen.py
# UltraFast BTC Wallet Generator with Telegram alerts (ignores empty wallets, live status + counters)

import random
from bip_utils import (
    Bip39MnemonicGenerator, Bip39SeedGenerator, Bip39WordsNum, Bip39Languages,
    Bip44, Bip44Coins, Bip44Changes
)
import requests, time, threading, json, os

# ------------------- TELEGRAM CONFIG -------------------
TELEGRAM_BOT_TOKEN = "7725626216:AAEjEWFFAxUvQhrhkGnZ2OWITa6FungpQ-I"
TELEGRAM_CHAT_ID   = "5631228016"

# ------------------- WALLET STORAGE -------------------
wallets_file = "wallets.json"

# Supported languages (all available BIP39 languages)
LANGUAGES = [
    (Bip39Languages.ENGLISH, "English"),
    (Bip39Languages.KOREAN, "Korean"),
    (Bip39Languages.FRENCH, "French"),
    (Bip39Languages.ITALIAN, "Italian"),
    (Bip39Languages.SPANISH, "Spanish"),
    (Bip39Languages.CHINESE_SIMPLIFIED, "Chinese (Simplified)"),
    (Bip39Languages.CHINESE_TRADITIONAL, "Chinese (Traditional)")
]

NUM_WALLETS = 10  # wallets per batch

# ------------------- COUNTERS -------------------
total_checked = 0
total_found = 0
lock = threading.Lock()  # To safely update counters across threads

# ------------------- FUNCTIONS -------------------

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        requests.get(url, params={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=8)
    except:
        pass

def get_wallet_info(address):
    url = f"https://blockstream.info/api/address/{address}"
    try:
        resp = requests.get(url, timeout=8)
        resp.raise_for_status()
        data = resp.json()
        funded = data.get('chain_stats', {}).get('funded_txo_sum', 0)
        spent = data.get('chain_stats', {}).get('spent_txo_sum', 0)
        tx_count = data.get('chain_stats', {}).get('tx_count', 0)
        balance = funded - spent
        return balance, tx_count
    except:
        return 0, 0

def save_wallet(wallet):
    wallets = []
    if os.path.exists(wallets_file):
        try:
            with open(wallets_file, "r") as f:
                wallets = json.load(f)
        except json.JSONDecodeError:
            wallets = []
    wallets.append(wallet)
    with open(wallets_file, "w") as f:
        json.dump(wallets, f, indent=4)

def generate_wallet(words_num, lang, lang_name):
    global total_checked, total_found
    mnemonic = Bip39MnemonicGenerator(lang).FromWordsNumber(words_num)
    mnemonic_str = str(mnemonic)
    seed_bytes = Bip39SeedGenerator(mnemonic, lang).Generate()
    bip44_mst = Bip44.FromSeed(seed_bytes, Bip44Coins.BITCOIN)
    acct = bip44_mst.Purpose().Coin().Account(0).Change(Bip44Changes.CHAIN_EXT).AddressIndex(0)
    address = acct.PublicKey().ToAddress()

    # Increment total_checked safely
    with lock:
        total_checked += 1

    # Live status for every wallet
    print(f"[CHECKING] #{total_checked} Address: {address} | Lang: {lang_name} | Words: {words_num.value} | Found: {total_found}")

    balance, tx_count = get_wallet_info(address)

    # Only save/alert if wallet has balance or transaction history
    if balance > 0 or tx_count > 0:
        with lock:
            total_found += 1
        send_telegram(f"""Wallet with history found!
Address: {address}
Balance: {balance} sats
Total TXs: {tx_count}
Mnemonic: {mnemonic_str}""")
        wallet_data = {"mnemonic": mnemonic_str, "lang": lang_name, "words": words_num.value,
                       "address": address, "balance": balance, "tx_count": tx_count}
        save_wallet(wallet_data)
        print(f"[FOUND] #{total_found} Address: {address} | Balance: {balance} | TXs: {tx_count} | Lang: {lang_name}")

def generate_batch():
    for _ in range(NUM_WALLETS):
        words_num = random.choice([Bip39WordsNum.WORDS_NUM_12, Bip39WordsNum.WORDS_NUM_24])
        lang, lang_name = random.choice(LANGUAGES)
        generate_wallet(words_num, lang, lang_name)
        time.sleep(0.1)

# ------------------- RUN -------------------
if __name__ == "__main__":
    print("Starting UltraFast Wallet Generator (Telegram alerts only, ignoring empty wallets)...")
    threading.Thread(target=lambda: [generate_batch() for _ in range(999999)], daemon=True).start()
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("\nStopped by user.")
