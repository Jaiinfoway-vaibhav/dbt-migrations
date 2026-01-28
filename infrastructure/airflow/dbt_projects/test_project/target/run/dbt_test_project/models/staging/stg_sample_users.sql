
  
    

  create  table "intellibooks"."dbt_test"."stg_sample_users__dbt_tmp"
  
  
    as
  
  (
    -- Staging model that creates sample user data
-- This simulates data that would come from MySQL



WITH sample_data AS (
    SELECT 
        1 as id,
        'admin@example.com' as email,
        'Admin User' as name,
        'active' as status,
        TRUE as is_verified,
        NOW() as created_at
    UNION ALL
    SELECT 2, 'john.doe@example.com', 'John Doe', 'active', TRUE, NOW()
    UNION ALL
    SELECT 3, 'jane.smith@example.com', 'Jane Smith', 'active', TRUE, NOW()
    UNION ALL
    SELECT 4, 'bob.wilson@example.com', 'Bob Wilson', 'inactive', FALSE, NOW()
    UNION ALL
    SELECT 5, 'alice.brown@example.com', 'Alice Brown', 'pending', FALSE, NOW()
)

SELECT * FROM sample_data
  );
  