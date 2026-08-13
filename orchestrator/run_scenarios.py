import os, subprocess, sys, json, textwrap

# Scenarios: tweak allowlist + EDR threshold + backup behavior
SCENARIOS = [
    ("baseline", {
        "ALLOWLIST_ENFORCED":"0",        # allow everything
        "EDR_QUARANTINE_AFTER":"999",    # off
        "BACKUP_DELAY_MS":"800", "BACKUP_FAIL_PROB":"0.0",
        "IMMUTABLE_BACKUPS":"0", "ROLLBACK_SKIP_IF_DISABLED":"1",
        "IO_THROTTLE_MS":"0",
        "SCENARIO_NAME":"baseline",
        "ALLOWLIST_CONTENT":"[]",
    }),
    ("edr_only", {
        "ALLOWLIST_ENFORCED":"0",
        "EDR_QUARANTINE_AFTER":"1",      # very sensitive
        "BACKUP_DELAY_MS":"800", "BACKUP_FAIL_PROB":"0.0",
        "IMMUTABLE_BACKUPS":"0", "ROLLBACK_SKIP_IF_DISABLED":"1",
        "IO_THROTTLE_MS":"0",
        "SCENARIO_NAME":"edr_only",
        "ALLOWLIST_CONTENT":"[]",
    }),
    ("backups_only", {
        "ALLOWLIST_ENFORCED":"0",
        "EDR_QUARANTINE_AFTER":"999",
        "BACKUP_DELAY_MS":"300", "BACKUP_FAIL_PROB":"0.0",
        "IMMUTABLE_BACKUPS":"0",
        "ROLLBACK_SKIP_IF_DISABLED":"1",
        "IO_THROTTLE_MS":"0",
        "SCENARIO_NAME":"backups_only",
        "ALLOWLIST_CONTENT":"[]",
    }),
    ("allowlist_only", {
        "ALLOWLIST_ENFORCED":"1",
        "EDR_QUARANTINE_AFTER":"999",
        "BACKUP_DELAY_MS":"800", "BACKUP_FAIL_PROB":"0.0",
        "IMMUTABLE_BACKUPS":"0", "ROLLBACK_SKIP_IF_DISABLED":"1",
        "IO_THROTTLE_MS":"0",
        "SCENARIO_NAME":"allowlist_only",
        # Only allow exfiltrate (e.g., encrypt gets blocked)
        "ALLOWLIST_CONTENT":'["exfiltrate"]',
    }),
    ("all_three", {
        "ALLOWLIST_ENFORCED":"1",
        "EDR_QUARANTINE_AFTER":"1",
        "BACKUP_DELAY_MS":"300", "BACKUP_FAIL_PROB":"0.0",
        "IMMUTABLE_BACKUPS":"1", "ROLLBACK_SKIP_IF_DISABLED":"1",
        "IO_THROTTLE_MS":"0",
        "SCENARIO_NAME":"all_three",
        # Allow nothing (block most actions)
        "ALLOWLIST_CONTENT":"[]",
    }),
]

def write_env(env: dict, path=".env"):
    with open(path, "w") as f:
        for k, v in env.items():
            if k != "ALLOWLIST_CONTENT":
                f.write(f"{k}={v}\n")

def seed_allowlist(content_json: str):
    # write allowlist.json into server container
    c = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
    if "lab-server" not in c.stdout:
        return
    subprocess.run([
        "docker", "exec", "lab-server",
        "bash", "-lc", f'printf %s {json.dumps(content_json)} > /data/allowlist.json'
    ], check=True)

def run_scenario(name: str, env: dict):
    print(f"\n=== Running scenario: {name} ===")
    write_env(env)
    subprocess.run(["docker-compose","down","-v"], check=True)
    subprocess.run(["docker-compose","up","--build","-d"], check=True)
    # seed allowlist content
    seed_allowlist(env.get("ALLOWLIST_CONTENT","[]"))
    # run trainer with env visible to Python
    merged = os.environ.copy(); merged.update(env)
    subprocess.run([sys.executable, "-m", "orchestrator.run_episode"], check=True, env=merged)

if __name__ == "__main__":
    wanted = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    for name, env in SCENARIOS:
        if wanted and name not in wanted:
            continue
        run_scenario(name, env)
    print("\nAll scenarios complete.")
