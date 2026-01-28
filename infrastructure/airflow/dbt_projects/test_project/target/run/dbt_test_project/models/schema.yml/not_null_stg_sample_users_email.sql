select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
    



select email
from "intellibooks"."dbt_test"."stg_sample_users"
where email is null



      
    ) dbt_internal_test