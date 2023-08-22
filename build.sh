#!/bin/bash

if [ "$1" = "http" ]; then
  sudo docker build -f Dockerfile-http -t mialo/gatebot_parking:http-test .
  sudo docker push mialo/gatebot_parking:http-test
else
  sudo docker build -t mialo/gatebot_parking:test .
  sudo docker push mialo/gatebot_parking:test
fi