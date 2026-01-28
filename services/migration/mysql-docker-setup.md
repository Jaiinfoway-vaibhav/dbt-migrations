# MySQL Docker Setup for Functions and Triggers

If you're running MySQL in Docker and getting errors about `log_bin_trust_function_creators`, use one of these solutions:

## Option 1: Add to Docker Run Command (Recommended)

Add the environment variable when starting MySQL:

```bash
docker run -d \
  --name mysql \
  -e MYSQL_ROOT_PASSWORD=yourpassword \
  -e MYSQL_DATABASE=mydb \
  -e MYSQL_USER=root \
  -e MYSQL_PASSWORD=yourpassword \
  -p 3306:3306 \
  mysql:8.0 \
  --log-bin-trust-function-creators=1
```

Or if using docker-compose, add to your service:

```yaml
services:
  mysql:
    image: mysql:8.0
    command: --log-bin-trust-function-creators=1
    environment:
      MYSQL_ROOT_PASSWORD: yourpassword
      MYSQL_DATABASE: mydb
    ports:
      - "3306:3306"
```

## Option 2: Set via SQL as Root User

Connect to your MySQL container as root and set it:

```bash
# Connect to MySQL container
docker exec -it <mysql-container-name> mysql -uroot -p

# Then run:
SET GLOBAL log_bin_trust_function_creators = 1;
```

## Option 3: Create Custom MySQL Config

Create a `my.cnf` file:

```ini
[mysqld]
log_bin_trust_function_creators=1
```

Then mount it in Docker:

```bash
docker run -d \
  --name mysql \
  -v /path/to/my.cnf:/etc/mysql/conf.d/custom.cnf \
  -e MYSQL_ROOT_PASSWORD=yourpassword \
  -p 3306:3306 \
  mysql:8.0
```

## Quick Fix for Existing Container

If your container is already running:

```bash
# 1. Connect as root
docker exec -it <mysql-container-name> mysql -uroot -p

# 2. Set the variable
SET GLOBAL log_bin_trust_function_creators = 1;

# 3. Verify
SHOW VARIABLES LIKE 'log_bin_trust_function_creators';
```

After setting this, re-run the seed script.
