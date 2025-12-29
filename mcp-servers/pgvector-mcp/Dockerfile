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
ENV POSTGRES_HOST=postgres
ENV POSTGRES_PORT=5432
ENV POSTGRES_DB=intellibooks
ENV POSTGRES_USER=admin
ENV POSTGRES_PASSWORD=devpassword123

EXPOSE 8023

CMD ["node", "dist/index.js"]
