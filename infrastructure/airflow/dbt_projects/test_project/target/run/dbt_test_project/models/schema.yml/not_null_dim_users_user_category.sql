select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
    



select user_category
from "intellibooks"."dbt_test"."dim_users"
where user_category is null



      
    ) dbt_internal_test