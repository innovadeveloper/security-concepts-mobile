# Endpoint de laboratorio para políticas firmadas

Este servicio solo sirve un archivo. El cliente nativo todavía no descarga ni aplica la política: el formato final de su contenido sigue pendiente. No publicar una política provisional como si activara la rotación.

```sh
server20@serverdevops:~/Documentos/DockerProjects/pins-service$ cat docker-compose.yml
   # services:
   # adjoe-pins:
   #    image: nginx:alpine
   #    restart: unless-stopped
   #    ports:
   #       - "9010:80"
   #    volumes:
   #       - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
   #       - ./data:/srv/pins:ro
server20@serverdevops:~/Documentos/DockerProjects/pins-service$ cat nginx.conf
   # server {
   #    listen 80;
   #    root /srv/pins;
   #    autoindex off;
   #    index pins.json;

   #    location = / {
   #       default_type application/json;
   #       try_files /pins.json =404;
   #    }

   #    location = /pins.json {
   #       default_type application/json;
   #       try_files $uri =404;
   #    }

   #    location = /security/pins {
   #       default_type application/json;
   #       try_files /pins.json =404;
   #    }

   #    location = /security/pins/ {
   #       default_type application/json;
   #       try_files /pins.json =404;
   #    }
   # }
server20@serverdevops:~/Documentos/DockerProjects/pins-service$ cat data/pins.json
   # {"status":"laboratory-endpoint-only"}
server20@serverdevops:~/Documentos/DockerProjects/pins-service$ tree
   # .
   # ├── data
   # │   └── pins.json
   # ├── docker-compose.yml
   # └── nginx.conf

   # 2 directories, 3 files
```