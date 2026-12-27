cmake_minimum_required(VERSION 3.22.1)
project(adjoe_protections LANGUAGES CXX)
add_library(adjoe_protection SHARED security_stub.cpp)
add_library(integrity SHARED integrity_stub.cpp)
