#!/usr/bin/env python3
"""
RPOW2 Python Miner untuk Termux
Simple mining script tanpa dependencies kompleks
"""

import hashlib
import json
import os
import sys
import time
import requests
from pathlib import Path
from urllib.parse import urljoin

# Colors untuk terminal
class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_header():
    """Print banner"""
    print(f"""
{Colors.CYAN}{Colors.BOLD}
╔═══════════════════════════════════╗
║  RPOW2 Python Miner for Termux    ║
║  Simple • Fast • No Dependencies   ║
╚═══════════════════════════════════╝
{Colors.RESET}
    """)

def log_info(msg):
    print(f"{Colors.BLUE}[INFO]{Colors.RESET} {msg}")

def log_success(msg):
    print(f"{Colors.GREEN}[✓]{Colors.RESET} {msg}")

def log_error(msg):
    print(f"{Colors.RED}[✗]{Colors.RESET} {msg}")

def log_warn(msg):
    print(f"{Colors.YELLOW}[!]{Colors.RESET} {msg}")

class RPOW2Miner:
    def __init__(self, cookie, api_base="https://api.rpow2.com"):
        self.cookie = cookie
        self.api_base = api_base
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36",
            "Cookie": f"rpow_session={cookie}",
        })
        self.hashes_computed = 0
        self.start_time = time.time()

    def get_me(self):
        """Get user info"""
        try:
            resp = self.session.get(f"{self.api_base}/me", timeout=10)
            if resp.status_code == 200:
                return resp.json()
            else:
                log_error(f"Get /me failed: {resp.status_code}")
                return None
        except Exception as e:
            log_error(f"Network error: {e}")
            return None

    def get_challenge(self):
        """Request mining challenge"""
        try:
            resp = self.session.post(f"{self.api_base}/challenge", json={}, timeout=10)
            if resp.status_code == 200:
                return resp.json()
            else:
                log_error(f"Challenge failed: {resp.status_code} - {resp.text}")
                return None
        except Exception as e:
            log_error(f"Network error: {e}")
            return None

    def submit_mint(self, challenge_id, nonce):
        """Submit proof of work"""
        try:
            resp = self.session.post(
                f"{self.api_base}/mint",
                json={"challenge_id": challenge_id, "nonce": nonce},
                timeout=10
            )
            if resp.status_code == 200:
                return resp.json()
            else:
                log_error(f"Mint failed: {resp.status_code} - {resp.text}")
                return None
        except Exception as e:
            log_error(f"Network error: {e}")
            return None

    def mine_pow(self, prefix_hex, difficulty_bits, max_iterations=100000000):
        """
        Mine proof of work
        SHA256(prefix || nonce_little_endian) dengan trailing zero bits >= difficulty
        """
        prefix = bytes.fromhex(prefix_hex)
        target_zeros = difficulty_bits
        
        log_info(f"Mining with difficulty {difficulty_bits} bits...")
        log_info(f"Prefix: {prefix_hex}")
        
        start_nonce = 0
        
        for nonce in range(start_nonce, start_nonce + max_iterations):
            # Nonce in little-endian 64-bit
            nonce_bytes = nonce.to_bytes(8, byteorder='little')
            preimage = prefix + nonce_bytes
            
            # SHA256
            digest = hashlib.sha256(preimage).digest()
            self.hashes_computed += 1
            
            # Count trailing zero bits
            trailing_zeros = 0
            for byte in reversed(digest):
                if byte == 0:
                    trailing_zeros += 8
                else:
                    # Count bits in this byte
                    for bit in range(8):
                        if (byte >> bit) & 1:
                            break
                        trailing_zeros += 1
                    break
            
            # Check if solution found
            if trailing_zeros >= target_zeros:
                elapsed = time.time() - self.start_time
                mhs = (self.hashes_computed / elapsed / 1_000_000)
                
                log_success(f"Solution found!")
                log_success(f"Nonce: {nonce}")
                log_success(f"Trailing zeros: {trailing_zeros}")
                log_success(f"Hashes: {self.hashes_computed:,}")
                log_success(f"Speed: {mhs:.2f} MH/s")
                
                return nonce
            
            # Log progress every 10M hashes
            if self.hashes_computed % 10_000_000 == 0:
                elapsed = time.time() - self.start_time
                mhs = (self.hashes_computed / elapsed / 1_000_000) if elapsed > 0 else 0
                print(f"  Progress: {self.hashes_computed:,} hashes | {mhs:.2f} MH/s", end='\r')
        
        log_warn("Max iterations reached, no solution found")
        return None

    def run_mining_cycle(self):
        """Run one complete mine-solve-submit cycle"""
        # 1. Get user info
        log_info("Checking account...")
        user = self.get_me()
        if not user:
            return False
        
        email = user.get("email", "unknown")
        balance = user.get("balance", 0)
        log_success(f"Account: {email}")
        log_success(f"Balance: {balance} RPOW")
        
        # 2. Request challenge
        log_info("Requesting challenge...")
        challenge = self.get_challenge()
        if not challenge:
            return False
        
        challenge_id = challenge.get("id")
        prefix = challenge.get("nonce_prefix")
        difficulty = challenge.get("difficulty")
        
        log_success(f"Challenge ID: {challenge_id}")
        log_success(f"Difficulty: {difficulty} bits")
        
        # 3. Mine
        log_info("Starting proof of work...")
        self.start_time = time.time()
        self.hashes_computed = 0
        
        nonce = self.mine_pow(prefix, difficulty)
        if nonce is None:
            return False
        
        # 4. Submit
        log_info("Submitting solution...")
        result = self.submit_mint(challenge_id, nonce)
        if not result:
            return False
        
        token = result.get("token", {})
        token_id = token.get("id", "unknown")
        log_success(f"Token minted: {token_id}")
        
        return True

def main():
    print_header()
    
    # Get cookie dari env variable
    cookie = os.getenv("RPOW_COOKIE")
    if not cookie:
        log_error("Cookie not found!")
        print(f"\n{Colors.BOLD}Setup:{Colors.RESET}")
        print("1. Login di browser: https://rpow2.com")
        print("2. Buka DevTools → Console")
        print("3. Ketik: document.cookie")
        print("4. Copy value rpow_session=...")
        print("5. Di Termux jalankan:")
        print(f"   {Colors.CYAN}export RPOW_COOKIE='...paste_cookie_tadi...'{Colors.RESET}")
        print(f"6. Jalankan script ini:")
        print(f"   {Colors.CYAN}python3 rpow2_miner.py{Colors.RESET}\n")
        sys.exit(1)
    
    # Initialize miner
    miner = RPOW2Miner(cookie)
    
    # Mining loop
    count = 0
    max_count = 0  # 0 = infinite
    
    try:
        while True:
            count += 1
            print(f"\n{Colors.BOLD}=== Mining Round {count} ==={Colors.RESET}")
            
            success = miner.run_mining_cycle()
            
            if not success:
                log_error("Mining cycle failed")
                break
            
            if max_count > 0 and count >= max_count:
                log_success(f"Completed {count} mining rounds!")
                break
            
            print()
    
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Mining stopped by user{Colors.RESET}")
        sys.exit(0)
    except Exception as e:
        log_error(f"Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
