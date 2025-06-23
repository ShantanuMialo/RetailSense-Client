#!/bin/bash

docker build -f Dockerfile -t mialo/retailsense:client .
docker push mialo/retailsense:client