FROM node:20-alpine

WORKDIR /web

COPY package.json package-lock.json* /web/
RUN npm install

COPY . /web/

EXPOSE 3000
CMD ["npm", "run", "dev"]