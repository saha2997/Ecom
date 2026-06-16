import time
import logging
from typing import Optional
import redis

logger = logging.getLogger(__name__)

class RateLimiter:
    """Redis-backed sliding window rate limiter with in-memory fallback."""
    
    def __init__(self, redis_url: str, rate_limit: int = 100, window_seconds: int = 60):
        self.rate_limit = rate_limit
        self.window_seconds = window_seconds
        
        try:
            self.redis_client: Optional[redis.Redis] = redis.from_url(redis_url, decode_responses=True)
            # Ping to confirm connection
            self.redis_client.ping()
            logger.info("Connected to Redis successfully for rate limiting.")
        except Exception as e:
            logger.warning(f"Could not connect to Redis: {e}. Falling back to in-memory rate limiter.")
            self.redis_client = None
            
        self.in_memory_db = {} # fallback: key -> list of timestamps

    def is_allowed(self, key: str) -> bool:
        """Determines if a request under the key should be allowed."""
        now = time.time()
        
        if self.redis_client:
            try:
                # Sliding window log using Redis sorted sets (zset)
                pipeline = self.redis_client.pipeline()
                clear_before = now - self.window_seconds
                
                # Remove timestamps older than the sliding window
                pipeline.zremrangebyscore(key, 0, clear_before)
                # Count elements in the set
                pipeline.zcard(key)
                # Add current timestamp
                pipeline.zadd(key, {str(now): now})
                # Set TTL on set
                pipeline.expire(key, self.window_seconds)
                
                _, current_count, _, _ = pipeline.execute()
                
                if current_count >= self.rate_limit:
                    return False
                return True
            except Exception as e:
                logger.error(f"Redis rate limiting failed: {e}. Using fallback.")
                # fallback to in-memory on redis command error
        
        # In-memory sliding window fallback
        timestamps = self.in_memory_db.get(key, [])
        clear_before = now - self.window_seconds
        # Filter timestamps
        timestamps = [t for t in timestamps if t > clear_before]
        self.in_memory_db[key] = timestamps
        
        if len(timestamps) >= self.rate_limit:
            return False
            
        self.in_memory_db[key].append(now)
        return True
