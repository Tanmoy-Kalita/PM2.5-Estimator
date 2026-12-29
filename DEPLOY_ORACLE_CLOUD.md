# Hosting PM2.5 Estimator for Free on Oracle Cloud (Always-On, No Sleep)

This guide deploys **all ML & Deep Learning models** (`scikit-learn`, `XGBoost`, `LightGBM`, `CatBoost`, `TensorFlow CPU`) on an **Oracle Cloud Always Free** VM using Docker — **\$0/month** and **never sleeps**.

> **Specs:** `VM.Standard.A1.Flex` (ARM64) — **2 OCPUs, 12 GB RAM**, 200 GB free block storage (current Always Free limit as of June 2026).

---

## 1. Create the Always Free VM

1. Sign up / log in at [cloud.oracle.com](https://cloud.oracle.com) (card verification required, \$0 charged for Always Free resources).
2. Go to **Compute → Instances → Create Instance**.
3. Configure:
   - **Image:** `Canonical Ubuntu 24.04` (or `22.04`)
   - **Shape:** `Ampere` → `VM.Standard.A1.Flex` → **2 OCPUs, 12 GB RAM** (labeled *Always Free Eligible*)
   - **Networking:** Leave default public subnet with **Assign a public IPv4 address** enabled.
   - **SSH Keys:** Download the private key (`.key`) or paste your public SSH key.
4. Click **Create** and wait until the status is **Running**. Note the **Public IP Address**.

---

## 2. Open Port 8501 in Oracle Cloud

Oracle Cloud blocks extra ports by default in **two** places:

### A. VCN Security List (Cloud Firewall)
1. On the Instance page, click the **Subnet** link → click the **Default Security List**.
2. Click **Add Ingress Rules**:
   - **Source CIDR:** `0.0.0.0/0`
   - **IP Protocol:** `TCP`
   - **Destination Port Range:** `8501`
3. Click **Add Ingress Rules**.

*(If you add HTTPS with a domain later, also open ports `80` and `443`.)*

### B. Ubuntu Firewall (`iptables` / `ufw`)
You'll open port `8501` inside the VM in Step 3 below.

---

## 3. SSH into the VM & Deploy with Docker

Connect from PowerShell or Terminal:
```bash
ssh -i path/to/your-key.key ubuntu@<YOUR_PUBLIC_IP>
```

Run these commands on the VM:
```bash
# 1. Update packages & install Docker + Git
sudo apt update && sudo apt upgrade -y
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
sudo apt install -y git

# 2. Open port 8501 on Ubuntu's firewall
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 8501 -j ACCEPT
sudo apt install -y iptables-persistent && sudo netfilter-persistent save

# 3. Reload docker group (or log out and SSH back in)
newgrp docker

# 4. Clone the repo and start the app
git clone https://github.com/Tanmoy-Kalita/PM2.5-Estimator.git
cd PM2.5-Estimator
docker compose up -d --build
```

Check that it's running and healthy:
```bash
docker compose ps
docker compose logs -f
```

Open in your browser:
```text
http://<YOUR_PUBLIC_IP>:8501
```

Because `docker-compose.yml` uses `restart: unless-stopped`, the app **never sleeps** and automatically restarts after crashes or VM reboots.

---

## 4. Updating the App Later

Since your local machine auto-syncs changes to GitHub, pulling updates onto Oracle Cloud is just:
```bash
cd ~/PM2.5-Estimator
git pull
docker compose up -d --build
```

---

## 5. (Optional) Free HTTPS Domain with Caddy

If you want `https://your-domain.com` instead of `http://<IP>:8501`:
1. Point your domain's `A` record to `<YOUR_PUBLIC_IP>`.
2. Open ports `80` and `443` in the VCN Security List and Ubuntu `iptables`.
3. Install Caddy and proxy to `localhost:8501`:
   ```bash
   sudo apt install -y caddy
   echo -e "your-domain.com {\n    reverse_proxy localhost:8501\n}" | sudo tee /etc/caddy/Caddyfile
   sudo systemctl reload caddy
   ```

---

## Local Docker Test (Optional)

If you have Docker Desktop installed locally:
```powershell
docker compose up --build
```
Then visit `http://localhost:8501`.
