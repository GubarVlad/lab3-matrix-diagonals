\set ON_ERROR_STOP on
SELECT 'CREATE DATABASE podcast_catalog ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'podcast_catalog')
\gexec
