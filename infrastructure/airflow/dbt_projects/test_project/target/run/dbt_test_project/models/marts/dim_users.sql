
  create view "intellibooks"."dbt_test"."dim_users__dbt_tmp"
    
    
  as (
    -- Marts model that transforms staging data
-- This demonstrates DBT transformation capabilities



SELECT 
    id,
    email,
    name,
    status,
    is_verified,
    UPPER(name) as name_uppercase,
    LOWER(name) as name_lowercase,
    SPLIT_PART(email, '@', 1) as email_local_part,
    SPLIT_PART(email, '@', 2) as email_domain,
    CASE 
        WHEN status = 'active' AND is_verified THEN 'verified_active'
        WHEN status = 'active' AND NOT is_verified THEN 'active_unverified'
        WHEN status = 'inactive' THEN 'inactive'
        ELSE 'pending'
    END as user_category,
    created_at,
    DATE(created_at) as created_date
FROM "intellibooks"."dbt_test"."stg_sample_users"
  );