
@echo off
setlocal EnableExtensions
title Automatic Python and Libraries Installer

cd /d "%~dp0"

set "LOG=%~dp0python_install_log.txt"
set "ERRLOG=%~dp0error_log.txt"
set "EXISTLOG=%~dp0already_exists_log.txt"
set "TMPOUT=%TEMP%\pip_package_output.txt"
set "PYEXE="
set "PYTAG="
set "PYVER="
set "PYLAUNCH="
set "WINBUILD="
set "ARCH=amd64"

echo ========================================================== > "%LOG%"
echo Started: %DATE% %TIME% >> "%LOG%"
echo Errors - started %DATE% %TIME% > "%ERRLOG%"
echo Already installed - started %DATE% %TIME% > "%EXISTLOG%"

REM ==========================================================
REM DETECT WINDOWS USING BUILD NUMBER
REM ==========================================================

for /f "tokens=3" %%A in ('reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuildNumber 2^>nul ^| find /i "CurrentBuildNumber"') do set "WINBUILD=%%A"

if not defined WINBUILD (
    echo ERROR: Windows version detection failed.
    echo Detection failed. >> "%LOG%"
    pause
    exit /b 1
)

echo Windows Build: %WINBUILD%
echo Windows Build: %WINBUILD% >> "%LOG%"

if %WINBUILD% LSS 9200 goto WINDOWS7
if %WINBUILD% EQU 9200 goto WINDOWS8
if %WINBUILD% EQU 9600 goto WINDOWS81
if %WINBUILD% LSS 22000 goto WINDOWS10
goto WINDOWS11

REM ==========================================================
REM WINDOWS 7
REM ==========================================================

:WINDOWS7

echo Windows 7 is not supported.
echo Windows 7 is not supported. >> "%LOG%"

powershell -NoProfile -Command "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('This software does not work on Windows 7.','Unsupported Windows','OK','Warning')" 2>nul

pause
exit /b 0

REM ==========================================================
REM WINDOWS 8
REM ==========================================================

:WINDOWS8

set "PYVER=3.8.10"
set "PYTAG=38"
set "PYLAUNCH=3.8"
set "PYURL=https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe"
set "PIP_OLD=1"

goto SELECT_ARCH

REM ==========================================================
REM WINDOWS 8.1
REM ==========================================================

:WINDOWS81

set "PYVER=3.12.10"
set "PYTAG=312"
set "PYLAUNCH=3.12"
set "PYURL=https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"

goto SELECT_ARCH

REM ==========================================================
REM WINDOWS 10
REM ==========================================================

:WINDOWS10

set "PYVER=3.14.6"
set "PYTAG=314"
set "PYLAUNCH=3.14"
set "PYURL=https://www.python.org/ftp/python/3.14.6/python-3.14.6-amd64.exe"

goto SELECT_ARCH

REM ==========================================================
REM WINDOWS 11
REM ==========================================================

:WINDOWS11

set "PYVER=3.14.6"
set "PYTAG=314"
set "PYLAUNCH=3.14"
set "PYURL=https://www.python.org/ftp/python/3.14.6/python-3.14.6-amd64.exe"

goto SELECT_ARCH

REM ==========================================================
REM CHECK SYSTEM ARCHITECTURE
REM ==========================================================

:SELECT_ARCH

if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "ARCH=arm64"

if /i "%PROCESSOR_ARCHITECTURE%"=="x86" if not defined PROCESSOR_ARCHITEW6432 set "ARCH=win32"

if "%ARCH%"=="win32" (
    if "%PYTAG%"=="38" set "PYURL=https://www.python.org/ftp/python/3.8.10/python-3.8.10.exe"
    if "%PYTAG%"=="312" set "PYURL=https://www.python.org/ftp/python/3.12.10/python-3.12.10.exe"

    if "%PYTAG%"=="314" (
        echo Python 3.14.6 32-bit installer is not supported by this script.
        echo Please use a supported 64-bit Windows system or a compatible Python version.
        echo 32-bit Python 3.14 is not configured. >> "%LOG%"
        pause
        exit /b 1
    )
)

if "%ARCH%"=="arm64" (
    set "PYURL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-arm64.exe"
)

echo.
echo Windows Architecture: %ARCH%
echo Selected Python: %PYVER%

echo Architecture: %ARCH% >> "%LOG%"
echo Python: %PYVER% >> "%LOG%"


REM ==========================================================
REM CHECK IF PYTHON IS ALREADY INSTALLED
REM ==========================================================

echo.
echo Checking existing Python installation...

REM First check Python Launcher
where py >nul 2>&1

if not errorlevel 1 (
    py -3 --version >nul 2>&1

    if not errorlevel 1 (
        set "PYEXE=py -3"
        echo Existing Python found using Python Launcher.
        goto PYTHON_FOUND
    )
)

REM Check Python command
where python >nul 2>&1

if not errorlevel 1 (
    python -c "import sys; exit(0 if sys.version_info.major == 3 else 1)" >nul 2>&1

    if not errorlevel 1 (
        set "PYEXE=python"
        echo Existing Python found.
        goto PYTHON_FOUND
    )
)

echo Python is not installed.
echo Installing new Python %PYVER%...

REM Continue with Python download and installation.


REM ==========================================================
REM DOWNLOAD PYTHON
REM ==========================================================

set "INSTALLER=%TEMP%\python-%PYVER%-installer.exe"

echo.
echo Downloading Python %PYVER% ...

echo Download URL: %PYURL% >> "%LOG%"

powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -Uri '%PYURL%' -OutFile '%INSTALLER%' -UseBasicParsing; exit 0 } catch { Write-Error $_; exit 1 }" >> "%LOG%" 2>&1

if errorlevel 1 (
    echo ERROR: Python download failed.
    echo Download failed. >> "%LOG%"
    pause
    exit /b 1
)

if not exist "%INSTALLER%" (
    echo ERROR: Installer file not found.
    pause
    exit /b 1
)

REM ==========================================================
REM INSTALL PYTHON
REM ==========================================================

echo.
echo Installing Python %PYVER% ...

"%INSTALLER%" /quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_launcher=1

if errorlevel 1 (
    echo ERROR: Python installation failed.
    echo Installation failed. >> "%LOG%"
    pause
    exit /b 1
)

REM ==========================================================
REM FIND PYTHON EXECUTABLE
REM ==========================================================

if "%ARCH%"=="amd64" set PYEXE="%ProgramFiles%\Python%PYTAG%\python.exe"

if "%ARCH%"=="win32" set PYEXE="%ProgramFiles(x86)%\Python%PYTAG%\python.exe"

if "%ARCH%"=="arm64" set PYEXE="%ProgramFiles%\Python%PYTAG%\python.exe"

if exist %PYEXE% goto PYTHON_FOUND

REM IMPORTANT: Clear invalid path before using launcher.

set "PYEXE="

where py >nul 2>&1

if errorlevel 1 (
    echo ERROR: Python executable not found.
    echo Python executable not found. >> "%LOG%"
    pause
    exit /b 1
)

set "PYEXE=py -%PYLAUNCH%"

:PYTHON_FOUND

echo.
echo Python executable: %PYEXE%

%PYEXE% --version

if errorlevel 1 (
    echo ERROR: Python is not working.
    pause
    exit /b 1
)

REM ==========================================================
REM PREPARE PIP
REM ==========================================================

echo.
echo Preparing pip...

%PYEXE% -m ensurepip --upgrade >> "%LOG%" 2>&1

if "%PIP_OLD%"=="1" (
    %PYEXE% -m pip install --upgrade "pip<25.1" >> "%LOG%" 2>&1
) else (
    %PYEXE% -m pip install --upgrade pip >> "%LOG%" 2>&1
)

REM ==========================================================
REM CHECK BUILT-IN MODULES
REM ==========================================================

echo.
echo Checking built-in Python modules...

%PYEXE% -c "import tkinter, tkinter.colorchooser, wave, functools; from functools import lru_cache; print('Built-in modules OK')" >> "%LOG%" 2>&1

if errorlevel 1 (
    echo WARNING: Built-in module check failed.
    echo Check Tkinter installation.
    echo Built-in module check failed. >> "%LOG%"
) else (
    echo Built-in modules OK.
)

REM ==========================================================
REM INSTALL THIRD-PARTY LIBRARIES
REM ==========================================================

echo.
echo Installing Python libraries...

set /a OK=0, EXIST=0, FAIL=0

call :INSTALL_PACKAGE customtkinter
call :INSTALL_PACKAGE dearpygui
call :INSTALL_PACKAGE flet
call :INSTALL_PACKAGE kivy
call :INSTALL_PACKAGE PyQt5
call :INSTALL_PACKAGE PyQt6
call :INSTALL_PACKAGE PySide6
call :INSTALL_PACKAGE PySimpleGUI
call :INSTALL_PACKAGE tkcalendar
call :INSTALL_PACKAGE toga
call :INSTALL_PACKAGE ttkbootstrap
call :INSTALL_PACKAGE wxPython
call :INSTALL_PACKAGE aiohttp
call :INSTALL_PACKAGE bottle
call :INSTALL_PACKAGE channels
call :INSTALL_PACKAGE dash
call :INSTALL_PACKAGE django
call :INSTALL_PACKAGE django-allauth
call :INSTALL_PACKAGE django-cors-headers
call :INSTALL_PACKAGE djangorestframework
call :INSTALL_PACKAGE falcon
call :INSTALL_PACKAGE fastapi
call :INSTALL_PACKAGE flask
call :INSTALL_PACKAGE flask-cors
call :INSTALL_PACKAGE flask-login
call :INSTALL_PACKAGE flask-sqlalchemy
call :INSTALL_PACKAGE flask-wtf
call :INSTALL_PACKAGE gradio
call :INSTALL_PACKAGE graphene
call :INSTALL_PACKAGE gunicorn
call :INSTALL_PACKAGE hypercorn
call :INSTALL_PACKAGE jinja2
call :INSTALL_PACKAGE litestar
call :INSTALL_PACKAGE nicegui
call :INSTALL_PACKAGE pydantic
call :INSTALL_PACKAGE pyramid
call :INSTALL_PACKAGE reflex
call :INSTALL_PACKAGE sanic
call :INSTALL_PACKAGE starlette
call :INSTALL_PACKAGE strawberry-graphql
call :INSTALL_PACKAGE streamlit
call :INSTALL_PACKAGE tornado
call :INSTALL_PACKAGE uvicorn
call :INSTALL_PACKAGE waitress
call :INSTALL_PACKAGE werkzeug
call :INSTALL_PACKAGE whitenoise
call :INSTALL_PACKAGE wtforms
call :INSTALL_PACKAGE authlib
call :INSTALL_PACKAGE beautifulsoup4
call :INSTALL_PACKAGE grpcio
call :INSTALL_PACKAGE html5lib
call :INSTALL_PACKAGE httpx
call :INSTALL_PACKAGE impacket
call :INSTALL_PACKAGE lxml
call :INSTALL_PACKAGE mechanicalsoup
call :INSTALL_PACKAGE netmiko
call :INSTALL_PACKAGE parsel
call :INSTALL_PACKAGE playwright
call :INSTALL_PACKAGE protobuf
call :INSTALL_PACKAGE pysnmp
call :INSTALL_PACKAGE python-nmap
call :INSTALL_PACKAGE pyzmq
call :INSTALL_PACKAGE requests
call :INSTALL_PACKAGE routeros-api
call :INSTALL_PACKAGE scrapy
call :INSTALL_PACKAGE selenium
call :INSTALL_PACKAGE Twisted
call :INSTALL_PACKAGE urllib3
call :INSTALL_PACKAGE websockets
call :INSTALL_PACKAGE aiosqlite
call :INSTALL_PACKAGE alembic
call :INSTALL_PACKAGE asyncpg
call :INSTALL_PACKAGE cassandra-driver
call :INSTALL_PACKAGE elasticsearch
call :INSTALL_PACKAGE motor
call :INSTALL_PACKAGE mysql-connector-python
call :INSTALL_PACKAGE mysqlclient
call :INSTALL_PACKAGE neo4j
call :INSTALL_PACKAGE oracledb
call :INSTALL_PACKAGE peewee
call :INSTALL_PACKAGE psycopg
call :INSTALL_PACKAGE psycopg2-binary
call :INSTALL_PACKAGE pymongo
call :INSTALL_PACKAGE pymysql
call :INSTALL_PACKAGE pyodbc
call :INSTALL_PACKAGE redis
call :INSTALL_PACKAGE sqlalchemy
call :INSTALL_PACKAGE sqlmodel
call :INSTALL_PACKAGE tortoise-orm
call :INSTALL_PACKAGE cython
call :INSTALL_PACKAGE dask
call :INSTALL_PACKAGE duckdb
call :INSTALL_PACKAGE modin
call :INSTALL_PACKAGE numba
call :INSTALL_PACKAGE numpy
call :INSTALL_PACKAGE pandas
call :INSTALL_PACKAGE pingouin
call :INSTALL_PACKAGE polars
call :INSTALL_PACKAGE pyarrow
call :INSTALL_PACKAGE scipy
call :INSTALL_PACKAGE statsmodels
call :INSTALL_PACKAGE sympy
call :INSTALL_PACKAGE vaex
call :INSTALL_PACKAGE xarray
call :INSTALL_PACKAGE ydata-profiling
call :INSTALL_PACKAGE altair
call :INSTALL_PACKAGE bokeh
call :INSTALL_PACKAGE folium
call :INSTALL_PACKAGE geopandas
call :INSTALL_PACKAGE graphviz
call :INSTALL_PACKAGE matplotlib
call :INSTALL_PACKAGE networkx
call :INSTALL_PACKAGE plotly
call :INSTALL_PACKAGE plotnine
call :INSTALL_PACKAGE pygal
call :INSTALL_PACKAGE seaborn
call :INSTALL_PACKAGE wordcloud
call :INSTALL_PACKAGE catboost
call :INSTALL_PACKAGE hyperopt
call :INSTALL_PACKAGE imbalanced-learn
call :INSTALL_PACKAGE joblib
call :INSTALL_PACKAGE lightgbm
call :INSTALL_PACKAGE lime
call :INSTALL_PACKAGE mlflow
call :INSTALL_PACKAGE optuna
call :INSTALL_PACKAGE prophet
call :INSTALL_PACKAGE scikit-learn
call :INSTALL_PACKAGE shap
call :INSTALL_PACKAGE wandb
call :INSTALL_PACKAGE xgboost
call :INSTALL_PACKAGE accelerate
call :INSTALL_PACKAGE flax
call :INSTALL_PACKAGE jax
call :INSTALL_PACKAGE keras
call :INSTALL_PACKAGE lightning
call :INSTALL_PACKAGE onnx
call :INSTALL_PACKAGE onnxruntime
call :INSTALL_PACKAGE tensorboard
call :INSTALL_PACKAGE tensorflow
call :INSTALL_PACKAGE timm
call :INSTALL_PACKAGE torch
call :INSTALL_PACKAGE torchaudio
call :INSTALL_PACKAGE torchvision
call :INSTALL_PACKAGE anthropic
call :INSTALL_PACKAGE chromadb
call :INSTALL_PACKAGE datasets
call :INSTALL_PACKAGE diffusers
call :INSTALL_PACKAGE faiss-cpu
call :INSTALL_PACKAGE gensim
call :INSTALL_PACKAGE google-genai
call :INSTALL_PACKAGE langchain
call :INSTALL_PACKAGE langgraph
call :INSTALL_PACKAGE llama-index
call :INSTALL_PACKAGE nltk
call :INSTALL_PACKAGE openai
call :INSTALL_PACKAGE peft
call :INSTALL_PACKAGE pinecone
call :INSTALL_PACKAGE qdrant-client
call :INSTALL_PACKAGE sentence-transformers
call :INSTALL_PACKAGE spacy
call :INSTALL_PACKAGE textblob
call :INSTALL_PACKAGE tiktoken
call :INSTALL_PACKAGE tokenizers
call :INSTALL_PACKAGE transformers
call :INSTALL_PACKAGE albumentations
call :INSTALL_PACKAGE easyocr
call :INSTALL_PACKAGE face-recognition
call :INSTALL_PACKAGE imageio
call :INSTALL_PACKAGE mediapipe
call :INSTALL_PACKAGE opencv-python
call :INSTALL_PACKAGE pillow
call :INSTALL_PACKAGE pytesseract
call :INSTALL_PACKAGE python-barcode
call :INSTALL_PACKAGE pyzbar
call :INSTALL_PACKAGE scikit-image
call :INSTALL_PACKAGE ultralytics
call :INSTALL_PACKAGE av
call :INSTALL_PACKAGE ffmpeg-python
call :INSTALL_PACKAGE gtts
call :INSTALL_PACKAGE librosa
call :INSTALL_PACKAGE moviepy
call :INSTALL_PACKAGE openai-whisper
call :INSTALL_PACKAGE pyaudio
call :INSTALL_PACKAGE pydub
call :INSTALL_PACKAGE pyttsx3
call :INSTALL_PACKAGE sounddevice
call :INSTALL_PACKAGE soundfile
call :INSTALL_PACKAGE speechrecognition
call :INSTALL_PACKAGE yt-dlp
call :INSTALL_PACKAGE fpdf2
call :INSTALL_PACKAGE markdown
call :INSTALL_PACKAGE openpyxl
call :INSTALL_PACKAGE pdfplumber
call :INSTALL_PACKAGE PyMuPDF
call :INSTALL_PACKAGE pypdf
call :INSTALL_PACKAGE python-docx
call :INSTALL_PACKAGE python-pptx
call :INSTALL_PACKAGE reportlab
call :INSTALL_PACKAGE weasyprint
call :INSTALL_PACKAGE xlrd
call :INSTALL_PACKAGE xlsxwriter
call :INSTALL_PACKAGE xlwings
call :INSTALL_PACKAGE argon2-cffi
call :INSTALL_PACKAGE bcrypt
call :INSTALL_PACKAGE certifi
call :INSTALL_PACKAGE cryptography
call :INSTALL_PACKAGE passlib
call :INSTALL_PACKAGE pycryptodome
call :INSTALL_PACKAGE pyjwt
call :INSTALL_PACKAGE pyOpenSSL
call :INSTALL_PACKAGE scapy
call :INSTALL_PACKAGE discord.py
call :INSTALL_PACKAGE keyboard
call :INSTALL_PACKAGE pyautogui
call :INSTALL_PACKAGE pynput
call :INSTALL_PACKAGE pyperclip
call :INSTALL_PACKAGE python-telegram-bot
call :INSTALL_PACKAGE pywin32
call :INSTALL_PACKAGE tweepy
call :INSTALL_PACKAGE twilio
call :INSTALL_PACKAGE watchdog
call :INSTALL_PACKAGE apache-airflow
call :INSTALL_PACKAGE apscheduler
call :INSTALL_PACKAGE celery
call :INSTALL_PACKAGE confluent-kafka
call :INSTALL_PACKAGE dagster
call :INSTALL_PACKAGE dramatiq
call :INSTALL_PACKAGE great-expectations
call :INSTALL_PACKAGE huey
call :INSTALL_PACKAGE kafka-python
call :INSTALL_PACKAGE luigi
call :INSTALL_PACKAGE pika
call :INSTALL_PACKAGE prefect
call :INSTALL_PACKAGE pyspark
call :INSTALL_PACKAGE rq
call :INSTALL_PACKAGE schedule
call :INSTALL_PACKAGE ansible
call :INSTALL_PACKAGE azure-storage-blob
call :INSTALL_PACKAGE boto3
call :INSTALL_PACKAGE docker
call :INSTALL_PACKAGE fabric
call :INSTALL_PACKAGE google-api-python-client
call :INSTALL_PACKAGE google-auth
call :INSTALL_PACKAGE google-auth-httplib2
call :INSTALL_PACKAGE google-auth-oauthlib
call :INSTALL_PACKAGE google-cloud-storage
call :INSTALL_PACKAGE invoke
call :INSTALL_PACKAGE kubernetes
call :INSTALL_PACKAGE paramiko
call :INSTALL_PACKAGE prometheus-client
call :INSTALL_PACKAGE psutil
call :INSTALL_PACKAGE pulumi
call :INSTALL_PACKAGE sentry-sdk
call :INSTALL_PACKAGE bandit
call :INSTALL_PACKAGE black
call :INSTALL_PACKAGE coverage
call :INSTALL_PACKAGE factory-boy
call :INSTALL_PACKAGE faker
call :INSTALL_PACKAGE flake8
call :INSTALL_PACKAGE hypothesis
call :INSTALL_PACKAGE isort
call :INSTALL_PACKAGE locust
call :INSTALL_PACKAGE mock
call :INSTALL_PACKAGE mypy
call :INSTALL_PACKAGE nox
call :INSTALL_PACKAGE pre-commit
call :INSTALL_PACKAGE pylint
call :INSTALL_PACKAGE pyright
call :INSTALL_PACKAGE pytest
call :INSTALL_PACKAGE pytest-asyncio
call :INSTALL_PACKAGE pytest-cov
call :INSTALL_PACKAGE pytest-mock
call :INSTALL_PACKAGE responses
call :INSTALL_PACKAGE ruff
call :INSTALL_PACKAGE tox
call :INSTALL_PACKAGE arcade
call :INSTALL_PACKAGE panda3d
call :INSTALL_PACKAGE pygame
call :INSTALL_PACKAGE pyglet
call :INSTALL_PACKAGE pymunk
call :INSTALL_PACKAGE PyOpenGL
call :INSTALL_PACKAGE ursina
call :INSTALL_PACKAGE astropy
call :INSTALL_PACKAGE biopython
call :INSTALL_PACKAGE bleak
call :INSTALL_PACKAGE cirq
call :INSTALL_PACKAGE control
call :INSTALL_PACKAGE gpiozero
call :INSTALL_PACKAGE paho-mqtt
call :INSTALL_PACKAGE pint
call :INSTALL_PACKAGE pymc
call :INSTALL_PACKAGE pyserial
call :INSTALL_PACKAGE python-escpos
call :INSTALL_PACKAGE pyusb
call :INSTALL_PACKAGE pyvisa
call :INSTALL_PACKAGE qiskit
call :INSTALL_PACKAGE rdkit
call :INSTALL_PACKAGE RPi.GPIO
call :INSTALL_PACKAGE shapely
call :INSTALL_PACKAGE simpy
call :INSTALL_PACKAGE backtrader
call :INSTALL_PACKAGE ccxt
call :INSTALL_PACKAGE pandas-ta
call :INSTALL_PACKAGE quantlib
call :INSTALL_PACKAGE TA-Lib
call :INSTALL_PACKAGE yfinance
call :INSTALL_PACKAGE zipline-reloaded
call :INSTALL_PACKAGE click
call :INSTALL_PACKAGE colorama
call :INSTALL_PACKAGE fire
call :INSTALL_PACKAGE prompt-toolkit
call :INSTALL_PACKAGE questionary
call :INSTALL_PACKAGE rich
call :INSTALL_PACKAGE tabulate
call :INSTALL_PACKAGE textual
call :INSTALL_PACKAGE tqdm
call :INSTALL_PACKAGE typer
call :INSTALL_PACKAGE auto-py-to-exe
call :INSTALL_PACKAGE build
call :INSTALL_PACKAGE cx-freeze
call :INSTALL_PACKAGE hatch
call :INSTALL_PACKAGE ipykernel
call :INSTALL_PACKAGE ipython
call :INSTALL_PACKAGE ipywidgets
call :INSTALL_PACKAGE jupyter
call :INSTALL_PACKAGE jupyterlab
call :INSTALL_PACKAGE notebook
call :INSTALL_PACKAGE nuitka
call :INSTALL_PACKAGE pdm
call :INSTALL_PACKAGE pip
call :INSTALL_PACKAGE pipenv
call :INSTALL_PACKAGE poetry
call :INSTALL_PACKAGE pyinstaller
call :INSTALL_PACKAGE setuptools
call :INSTALL_PACKAGE twine
call :INSTALL_PACKAGE uv
call :INSTALL_PACKAGE virtualenv
call :INSTALL_PACKAGE wheel
call :INSTALL_PACKAGE arrow
call :INSTALL_PACKAGE attrs
call :INSTALL_PACKAGE cachetools
call :INSTALL_PACKAGE jsonschema
call :INSTALL_PACKAGE loguru
call :INSTALL_PACKAGE marshmallow
call :INSTALL_PACKAGE more-itertools
call :INSTALL_PACKAGE orjson
call :INSTALL_PACKAGE packaging
call :INSTALL_PACKAGE pendulum
call :INSTALL_PACKAGE pygments
call :INSTALL_PACKAGE python-dateutil
call :INSTALL_PACKAGE python-dotenv
call :INSTALL_PACKAGE pytz
call :INSTALL_PACKAGE pyyaml
call :INSTALL_PACKAGE qrcode
call :INSTALL_PACKAGE six
call :INSTALL_PACKAGE structlog
call :INSTALL_PACKAGE tenacity
call :INSTALL_PACKAGE toml
call :INSTALL_PACKAGE toolz
call :INSTALL_PACKAGE ujson
call :INSTALL_PACKAGE faster-whisper
call :INSTALL_PACKAGE argostranslate
call :INSTALL_PACKAGE python-vlc

REM ==========================================================
REM FINISHED
REM ==========================================================

echo.
echo ==========================================================
echo INSTALLATION FINISHED
echo ==========================================================
echo Windows Build: %WINBUILD%
echo Python Version: %PYVER%
echo Installed now: %OK%
echo Already installed: %EXIST%
echo Failed: %FAIL%
echo Log File: %LOG%
echo Error File: %ERRLOG%
echo Already Exists File: %EXISTLOG%
echo Installed %OK%, already installed %EXIST%, failed %FAIL% >> "%LOG%"
echo ==========================================================

echo Finished: %DATE% %TIME% >> "%LOG%"

pause
exit /b 0

REM ==========================================================
REM PACKAGE INSTALL FUNCTION
REM ==========================================================

:INSTALL_PACKAGE

echo.
echo Checking %~1 ...
echo [PACKAGE] %~1 >> "%LOG%"

%PYEXE% -m pip show "%~1" >nul 2>&1

if not errorlevel 1 (
    echo ALREADY INSTALLED: %~1
    echo [ALREADY INSTALLED] %~1 >> "%LOG%"
    echo %~1 >> "%EXISTLOG%"
    set /a EXIST+=1
    exit /b 0
)

echo Installing %~1 ...
%PYEXE% -m pip install --prefer-binary --disable-pip-version-check "%~1" > "%TMPOUT%" 2>&1

if errorlevel 1 (
    echo FAILED: %~1
    echo [FAILED] %~1 >> "%LOG%"
    echo. >> "%ERRLOG%"
    echo ========== [FAILED] %~1 ========== >> "%ERRLOG%"
    type "%TMPOUT%" >> "%ERRLOG%"
    set /a FAIL+=1
) else (
    echo SUCCESS: %~1
    echo [SUCCESS] %~1 >> "%LOG%"
    set /a OK+=1
)

type "%TMPOUT%" >> "%LOG%"
del "%TMPOUT%" >nul 2>&1

exit /b 0
