FROM node:20-alpine

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm install

# Copy source
COPY . .

# Build
RUN npm run build

# Set default environment variables
ENV FS_BASE_PATH=/data
ENV FS_MAX_FILE_SIZE=10485760

# Create data directory
RUN mkdir -p /data

EXPOSE 8022

CMD ["node", "dist/index.js"]
