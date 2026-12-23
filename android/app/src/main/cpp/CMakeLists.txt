cmake_minimum_required(VERSION 3.22.1)
project(runtime_integrity_lab LANGUAGES CXX)
add_library(target SHARED target/target.cpp)
target_compile_features(target PRIVATE cxx_std_17)
