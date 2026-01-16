# HTTPS Setup Guide for Meeting Functionality

## Problem

Meeting recording functionality requires microphone access via `navigator.mediaDevices.getUserMedia()`, which **only works over HTTPS** for security reasons (except on localhost).

**Current Error**:
```
getUserMedia: Your browser does not support microphone access.
```

**Root Cause**: Accessing the application via HTTP (`http://35.209.138.158/`) instead of HTTPS.

---

## Why HTTPS is Required

Modern browsers restrict microphone and camera access to secure contexts only:
- ✅ HTTPS connections (`https://...`)
- ✅ Localhost (`http://localhost` or `http://127.0.0.1`)
- ❌ HTTP over IP address (`http://35.209.138.158/`)
- ❌ HTTP over domain (`http://example.com`)

This is a **browser security policy**, not something we can bypass in code.

---

## Solution Options

### Option 1: Set up HTTPS with Let's Encrypt (Recommended for Production)

This is the **best long-term solution** for production deployment.

#### Prerequisites:
- Domain name pointing to your server (e.g., `intellibooks.example.com` → `35.209.138.158`)
- Port 80 and 443 open on your firewall

#### Steps:

**1. Point a domain to your server**:
```bash
# Update DNS A record:
# intellibooks.example.com → 35.209.138.158
```

**2. Install Certbot**:
```bash
ssh Lenovo@35.209.138.158

# Install certbot
sudo apt update
sudo apt install -y certbot python3-certbot-nginx
```

**3. Get SSL certificate**:
```bash
# If using nginx
sudo certbot --nginx -d intellibooks.example.com

# If using standalone (no web server)
sudo certbot certonly --standalone -d intellibooks.example.com
```

**4. Configure your web server** (nginx example):
```nginx
server {
    listen 443 ssl http2;
    server_name intellibooks.example.com;

    ssl_certificate /etc/letsencrypt/live/intellibooks.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/intellibooks.example.com/privkey.pem;

    # Proxy to your app
    location / {
        proxy_pass http://localhost:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_cache_bypass $http_upgrade;
    }

    # WebSocket proxy
    location /ws/ {
        proxy_pass http://localhost:8004;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}

# Redirect HTTP to HTTPS
server {
    listen 80;
    server_name intellibooks.example.com;
    return 301 https://$server_name$request_uri;
}
```

**5. Restart nginx**:
```bash
sudo nginx -t  # Test configuration
sudo systemctl restart nginx
```

**6. Auto-renewal**:
```bash
# Certbot automatically sets up renewal
# Verify it works:
sudo certbot renew --dry-run
```

**7. Access via HTTPS**:
```
https://intellibooks.example.com/
```

---

### Option 2: Self-Signed Certificate (Development/Testing)

Good for testing HTTPS locally, but browsers will show security warnings.

#### Steps:

**1. Generate self-signed certificate**:
```bash
ssh Lenovo@35.209.138.158

# Create certificate directory
sudo mkdir -p /etc/ssl/certs/intellibooks
cd /etc/ssl/certs/intellibooks

# Generate certificate (valid for 365 days)
sudo openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout privkey.pem \
  -out fullchain.pem \
  -subj "/CN=35.209.138.158"
```

**2. Configure nginx** (similar to Option 1, but use self-signed cert paths):
```nginx
server {
    listen 443 ssl http2;
    server_name 35.209.138.158;

    ssl_certificate /etc/ssl/certs/intellibooks/fullchain.pem;
    ssl_certificate_key /etc/ssl/certs/intellibooks/privkey.pem;

    # ... rest of config
}
```

**3. Access via HTTPS**:
```
https://35.209.138.158/
```

**Note**: Browser will show "Not secure" warning. You'll need to accept the certificate manually.

---

### Option 3: Chrome Insecure Origins Flag (Temporary Testing Only)

**⚠️ WARNING**: This is a **temporary workaround for testing only**. Not suitable for production or sharing with other users.

#### Steps:

**1. Open Chrome flags**:
```
chrome://flags/#unsafely-treat-insecure-origin-as-secure
```

**2. Add your HTTP URL**:
```
http://35.209.138.158
```

**3. Relaunch Chrome**

**4. Access the app**:
```
http://35.209.138.158/
```

Microphone access should now work over HTTP (in Chrome only).

**Limitations**:
- Only works in Chrome
- Only works on the specific computer where you set this flag
- Not suitable for production
- Security risk - only use for testing

---

### Option 4: Use Localhost for Development

If the browser is running **on the same machine** as the server:

```bash
# Access via localhost instead of IP
http://localhost:3000/

# Or if using port 80
http://localhost/
```

getUserMedia works on localhost even over HTTP.

---

## Recommended Approach

### For Production:
✅ **Option 1: Let's Encrypt with domain name**
- Professional setup
- Free SSL certificates
- Auto-renewal
- Trusted by all browsers
- No security warnings

### For Development/Testing:
✅ **Option 4: Use localhost**
- Simplest for local development
- No certificate needed
- Works immediately

🟨 **Option 2: Self-signed certificate**
- Good for testing HTTPS setup
- Requires accepting browser warning

❌ **Option 3: Chrome flags**
- Last resort only
- Not recommended

---

## Deployment Checklist

After setting up HTTPS:

### 1. Update Environment Variables

If your `.env` files have hardcoded URLs, update them:

```bash
# .env or .env.production
NEXT_PUBLIC_WEBSOCKET_URL=wss://intellibooks.example.com
NEXT_PUBLIC_API_URL=https://intellibooks.example.com
```

Note: `ws://` becomes `wss://` (WebSocket Secure)

### 2. Rebuild Frontend

```bash
cd apps/ui
npm run build
pm2 restart ui
```

### 3. Test Meeting Functionality

1. Access via HTTPS: `https://intellibooks.example.com/`
2. Open Meetings modal
3. Click "Start Recording"
4. Browser should prompt for microphone permission
5. ✅ Recording should start without errors

### 4. Verify in Console

Check browser console:
- ✅ No "getUserMedia" errors
- ✅ No HTTPS warnings
- ✅ WebSocket connects with `wss://` (not `ws://`)

---

## Troubleshooting

### "Mixed Content" errors

If you see mixed content errors after setting up HTTPS:

**Problem**: Page loaded via HTTPS but tries to load resources via HTTP

**Solution**: Ensure all URLs use HTTPS:
- WebSocket URLs should use `wss://` not `ws://`
- API URLs should use `https://` not `http://`
- Update environment variables and rebuild

### Certificate not trusted

**Problem**: Browser shows "Your connection is not private"

**For Let's Encrypt**: Should not happen - verify cert was issued correctly
**For self-signed**: Expected - click "Advanced" → "Proceed anyway"

### Certbot fails with "Port 80 already in use"

**Problem**: Another service is using port 80

**Solution**: Stop the service temporarily:
```bash
sudo systemctl stop nginx  # or apache2, or your service
sudo certbot certonly --standalone -d intellibooks.example.com
sudo systemctl start nginx
```

### Meeting still not working after HTTPS setup

1. **Clear browser cache**: Hard refresh with Ctrl+Shift+R
2. **Check console**: Look for specific error messages
3. **Verify WebSocket**: Should use `wss://` not `ws://`
4. **Check environment**: Ensure variables updated and app rebuilt

---

## Cost

### Let's Encrypt:
- ✅ **FREE** forever
- Auto-renewal included
- Unlimited certificates

### Domain Name:
- 🟨 **~$10-15/year** (e.g., from Namecheap, GoDaddy)
- Not required if using IP address + self-signed cert (but not recommended)

### Self-signed Certificate:
- ✅ **FREE** but shows browser warnings

---

## Security Best Practices

After setting up HTTPS:

1. **Force HTTPS redirect**: Redirect all HTTP traffic to HTTPS
2. **HSTS header**: Tell browsers to always use HTTPS
   ```nginx
   add_header Strict-Transport-Security "max-age=31536000" always;
   ```
3. **Secure WebSocket**: Use `wss://` not `ws://`
4. **Update CSP headers**: Ensure Content Security Policy allows HTTPS resources

---

## Next Steps

1. **Decide on solution**: Let's Encrypt (production) or localhost (dev)
2. **Set up domain** (if using Let's Encrypt)
3. **Install SSL certificate**
4. **Update environment variables** to use HTTPS/WSS
5. **Rebuild and deploy**
6. **Test meeting functionality**

Once HTTPS is set up, the meeting recording feature will work perfectly! 🎉

---

## Support

If you encounter issues during HTTPS setup:

1. **Check nginx config**: `sudo nginx -t`
2. **Check certbot logs**: `sudo cat /var/log/letsencrypt/letsencrypt.log`
3. **Verify DNS**: `nslookup intellibooks.example.com`
4. **Check firewall**: `sudo ufw status` (ports 80, 443 should be open)
5. **Test SSL**: https://www.ssllabs.com/ssltest/

Share error messages for further debugging.
