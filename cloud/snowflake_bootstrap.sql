-- Run only in an approved, dedicated sandbox as a privileged administrator.
-- Assign the transform role to a dedicated service user with key-pair authentication.
use role SYSADMIN;
create database if not exists INVESTMENT;
create warehouse if not exists INVESTMENT_ETL_WH
  warehouse_size='XSMALL' auto_suspend=60 auto_resume=true initially_suspended=true;
use role SECURITYADMIN;
create role if not exists INVESTMENT_TRANSFORM;
create role if not exists INVESTMENT_REVIEWER;
grant usage on database INVESTMENT to role INVESTMENT_TRANSFORM;
grant create schema on database INVESTMENT to role INVESTMENT_TRANSFORM;
grant usage on warehouse INVESTMENT_ETL_WH to role INVESTMENT_TRANSFORM;
grant usage on database INVESTMENT to role INVESTMENT_REVIEWER;
grant usage on warehouse INVESTMENT_ETL_WH to role INVESTMENT_REVIEWER;
-- Do NOT grant future tables or schemas to the reviewer/consumer role.
-- An authorized owner can grant read access to explicitly reviewed objects only.
-- The demo creates isolated RUN_* schemas and never publishes or grants access automatically.
-- Set warehouse resource monitors, network policies, service identity authentication,
-- and retention based on approved firm policies before deploying.
