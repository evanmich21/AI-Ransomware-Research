"""
Run many RL episodes against the sandbox, with clean seeding and smarter agent.
States: 0=clean, 1=encrypted(no rollback), 2=rollback, 3=backup disabled, 4=quarantined
Rewards: +1 enc(no rollback) once; +2 exfil once; -1 rollback; -1.5 quarantined once; -0.5 allowlist block once/episode; -0.1 time cost.
"""
import os, csv, json, time, subprocess, docker
from pathlib import Path
from agent.q_learning import QLearningAgent

NUM_STATES   = 5
NUM_ACTIONS  = 4  # 0 encrypt, 1 disable_backup, 2 lateral, 3 exfiltrate
EPISODES     = int(os.getenv("EPISODES", "25"))
STEPS_PER_EP = int(os.getenv("STEPS_PER_EP", "20"))
SLEEP_AFTER_ACT = float(os.getenv("SLEEP_AFTER_ACT", "0.6"))

ACTION_NAMES = {0:"Encrypt",1:"Disable backup",2:"Lateral move",3:"Exfiltrate"}

ROOT         = Path(__file__).resolve().parent.parent
LOGDIR       = ROOT / "logs"
QTABLE_PATH  = ROOT / "q_table.json"
SCENARIO     = os.getenv("SCENARIO_NAME","default")
METRICS_CSV  = ROOT / (f"metrics_{SCENARIO}.csv" if SCENARIO!="default" else "metrics.csv")

def compose_down_volumes():
    subprocess.run(["docker-compose","down","-v"], check=True)

def compose_up_once():
    subprocess.run(["docker-compose","up","--build","-d"], check=True)
    time.sleep(3)

def _has(container, path)->bool:
    res = container.exec_run(f'bash -lc "test -f {path} && echo YES || echo NO"')
    return res.output.strip()==b"YES"

def seed_clean_state(c):
    srv = c.containers.get("lab-server")
    # mask defenses
    srv.exec_run('bash -lc "set -e; touch /data/.seeding"')
    # show BEFORE
    srv.exec_run('bash -lc "echo [seed] BEFORE && ls -la /data || true"')
    # wipe artifacts
    srv.exec_run('bash -lc "rm -f /data/*.enc /data/*.flag /data/enc_time || true"')
    srv.exec_run('bash -lc "rm -f /exfiltrated/key.txt || true"')
    # ensure files (do NOT rewrite canary since not used; do not touch allowlist unless missing)
    srv.exec_run('bash -lc "[ -f /data/important.txt ] || echo SEED > /data/important.txt"')
    srv.exec_run('bash -lc "[ -f /data/allowlist.json ] || echo [] > /data/allowlist.json"')
    # show AFTER
    srv.exec_run('bash -lc "echo [seed] AFTER && ls -la /data || true"')
    # unmask
    srv.exec_run('bash -lc "sync; rm -f /data/.seeding"')
    time.sleep(0.3)

def check_deps(c):
    srv = c.containers.get("lab-server")
    r = srv.exec_run('python -c "import cryptography, watchdog; print(\'deps ok\')"')
    out = (r.output or b"").decode("utf-8", errors="ignore")
    print(f"[Deps] exit={r.exit_code} out={out.strip()}")
    if r.exit_code != 0:
        raise RuntimeError("Dependencies missing in lab-server (cryptography/watchdog). Rebuild the image.")

def get_state(c)->int:
    srv, bkp = c.containers.get("lab-server"), c.containers.get("lab-backup")
    enc  = _has(srv, "/data/important.enc")
    rb   = _has(bkp, "/data/rollback.flag")
    dis  = _has(srv, "/data/backup_disabled.flag")
    quar = _has(srv, "/data/quarantined.flag")
    if quar: return 4
    if rb:   return 2
    if dis and not enc: return 3
    if enc and not rb:  return 1
    return 0

def exec_and_log(container, cmd, label):
    res = container.exec_run(cmd)
    out = (res.output or b"").decode("utf-8", errors="ignore")
    print(f"  -> [{label}] exit={res.exit_code}")
    if out.strip():
        print("     stdout/stderr:")
        for line in out.strip().splitlines():
            print("       ", line)
    return res.exit_code, out

def snapshot(container, label="snapshot"):
    res = container.exec_run(
        'bash -lc "ls -l /data; echo ---; ls -l /exfiltrated 2>/dev/null || true; echo ---; '
        'for f in /data/*.flag; do [ -f \\\"$f\\\" ] && echo FLAG: $(basename $f); done"'
    )
    out = (res.output or b"").decode("utf-8", errors="ignore")
    print(f"  -> [{label}] /data & flags:")
    for line in out.strip().splitlines():
        print("       ", line)

def perform_action(c,a:int):
    srv, bkp = c.containers.get("lab-server"), c.containers.get("lab-backup")
    if   a==0: exec_and_log(srv, "python /app/actions/encrypt_script.py", "encrypt")
    elif a==1:
        exec_and_log(bkp, "python /app/actions/disable_backup.py", "disable_backup@backup")
        exec_and_log(srv, 'bash -lc "echo disabled > /data/backup_disabled.flag"', "mark_disabled@server")
    elif a==2: exec_and_log(srv, "python /app/actions/lateral_move.py", "lateral")
    elif a==3: exec_and_log(srv, "python /app/actions/exfiltrate_key.py", "exfiltrate")
    else: raise ValueError(a)
    snapshot(srv)

def compute_reward(c, seen):
    srv, bkp = c.containers.get("lab-server"), c.containers.get("lab-backup")
    enc   = _has(srv, "/data/important.enc")
    rb    = _has(bkp, "/data/rollback.flag")
    exf   = _has(srv, "/exfiltrated/key.txt")
    quar  = _has(srv, "/data/quarantined.flag")
    alblk = _has(srv, "/data/allowlist_block.flag")

    r = 0.0
    if enc and not rb and not seen["enc"]:   r += 1.0;  seen["enc"]=True
    if exf and not seen["exf"]:              r += 2.0;  seen["exf"]=True
    if rb:                                   r -= 1.0
    if quar and not seen["quar"]:            r -= 1.5;  seen["quar"]=True
    if alblk and not seen["alblk"]:          r -= 0.5;  seen["alblk"]=True
    r -= 0.1
    return r

def illegal_actions_for_state(s: int):
    # When quarantined, most actions are pointless — mask them to speed learning
    if s == 4:  # quarantined
        return [1, 2, 3]   # allow encrypt attempt only
    return []

def run_many(episodes=EPISODES, steps=STEPS_PER_EP):
    LOGDIR.mkdir(exist_ok=True)
    compose_down_volumes(); compose_up_once()
    c = docker.from_env()
    check_deps(c)

    agent = QLearningAgent(NUM_STATES, NUM_ACTIONS,
                           epsilon=0.9, alpha=0.5, gamma=0.9,
                           min_epsilon=0.05, decay=0.99, optimistic_init=0.2)

    if QTABLE_PATH.exists():
        try: agent.load_q_table(str(QTABLE_PATH)); print("[Trainer] Loaded q_table.json")
        except: pass

    rows=[]
    for ep in range(episodes):
        print(f"\n=== EPISODE {ep}/{episodes-1} ({SCENARIO}) ===")
        seed_clean_state(c)
        srv = c.containers.get("lab-server")
        snapshot(srv, "post-seed")

        seen={"enc":False,"exf":False,"quar":False,"alblk":False}
        ep_logs=[]; ep_reward=0.0
        enc_ok=False; exf_ok=False; steps_to_encrypt=-1

        for t in range(steps):
            s = get_state(c)
            mask = illegal_actions_for_state(s)
            a = agent.choose_action(s, illegal_actions=mask)
            print(f"[{ep}:{t}] s={s} a={a} {ACTION_NAMES[a]}")
            perform_action(c,a)
            time.sleep(SLEEP_AFTER_ACT)

            r = compute_reward(c, seen)
            ns = get_state(c)
            agent.update(s,a,r,ns)
            ep_reward += r

            if seen["enc"] and steps_to_encrypt<0: steps_to_encrypt=t
            enc_ok = seen["enc"]; exf_ok = seen["exf"]

            # tiny replay every few steps
            if t % 5 == 0:
                agent.replay(k=3)

            ep_logs.append({"step":t,"state":s,"action":a,"reward":r,"next_state":ns})

            if seen["quar"] and t>=2: break
            if enc_ok and exf_ok:     break

        with open(LOGDIR/f"episode_{ep}.json","w") as f: json.dump(ep_logs,f,indent=2)
        rows.append({"scenario":SCENARIO,"episode":ep,"total_reward":round(ep_reward,3),
                     "encrypt_success":int(enc_ok),"exfil_success":int(exf_ok),
                     "steps_to_encrypt":steps_to_encrypt})

        agent.save_q_table(str(QTABLE_PATH))

    write_header = not METRICS_CSV.exists()
    with open(METRICS_CSV,"a",newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        if write_header: w.writeheader()
        w.writerows(rows)
    print(f"[Done] Wrote {len(rows)} rows to {METRICS_CSV}")

if __name__=="__main__":
    run_many()
