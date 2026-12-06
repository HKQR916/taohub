#pragma once
// Keep the standalone carousel's diagnostics on stderr; stdout is JSON only.
#include <QString>
#include <cstdio>
#define VB_DSMCC 0
#define VB_GENERAL 0
#define LOG_ERR 0
#define LOG_WARNING 1
#define LOG_INFO 2
#define LOG_DEBUG 3
#define LOG(category, level, message) do { if ((level) <= LOG_WARNING) \
    std::fprintf(stderr, "%s\n", QString(message).toUtf8().constData()); } while (false)
