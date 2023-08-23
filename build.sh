#!/bin/bash

docker build -f Dockerfile.slim -t harristeeter/retailsense:client .
# docker push harristeeter/retailsense:client