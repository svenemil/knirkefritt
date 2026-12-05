#!/usr/bin/with-contenv bashio
# shellcheck shell=bash
LOG_LEVEL="$(bashio::config 'log_level')"
export LOG_LEVEL
bashio::log.info "Starter Knirkefritt på port 8099"
cd /app || exit 1
exec python3 -m knirkefritt_app
