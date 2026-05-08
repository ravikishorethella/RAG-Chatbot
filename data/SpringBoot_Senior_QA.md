# Spring Boot — Senior Q&A

**Goal:** Performance, architecture, and production Spring Boot.

---

## Q1. How does Spring Boot auto-configuration work and how do you create a custom starter?

**How auto-configuration works:**

1. `@EnableAutoConfiguration` imports `AutoConfigurationImportSelector`.
2. It reads `META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports` (Spring Boot 3.x).
3. Each listed class is annotated with `@AutoConfiguration` + `@ConditionalOn*` to decide if it should activate.

```java
// Spring Boot's DataSourceAutoConfiguration (simplified)
@AutoConfiguration
@ConditionalOnClass({ DataSource.class, EmbeddedDatabaseType.class })  // only if on classpath
@ConditionalOnMissingBean(DataSource.class)                             // only if not already defined
@EnableConfigurationProperties(DataSourceProperties.class)
public class DataSourceAutoConfiguration {
    @Bean
    public DataSource dataSource(DataSourceProperties props) {
        return props.initializeDataSourceBuilder().build();
    }
}
```

**Creating a custom starter (e.g., `audit-spring-boot-starter`):**

```
audit-spring-boot-starter/
  src/main/java/com/example/audit/
    AuditAutoConfiguration.java
    AuditProperties.java
    AuditService.java
  src/main/resources/
    META-INF/spring/
      org.springframework.boot.autoconfigure.AutoConfiguration.imports
```

```java
// AuditProperties.java
@ConfigurationProperties(prefix = "audit")
public record AuditProperties(boolean enabled, String logLevel) {}

// AuditAutoConfiguration.java
@AutoConfiguration
@ConditionalOnProperty(prefix = "audit", name = "enabled", havingValue = "true", matchIfMissing = true)
@EnableConfigurationProperties(AuditProperties.class)
public class AuditAutoConfiguration {
    @Bean
    @ConditionalOnMissingBean
    public AuditService auditService(AuditProperties props) {
        return new AuditService(props);
    }
}
```

```
# META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports
com.example.audit.AuditAutoConfiguration
```

---

## Q2. How does Spring AOP work and what are its use cases?

**Core concepts:**
- **Aspect** — cross-cutting concern (logging, security, caching).
- **Pointcut** — expression defining *where* to apply (which methods).
- **Advice** — code to run (before, after, around the target method).
- **Join point** — specific execution point (method call).

```java
@Aspect
@Component
public class LoggingAspect {

    private static final Logger log = LoggerFactory.getLogger(LoggingAspect.class);

    // Pointcut: all methods in any class inside the service package
    @Pointcut("execution(* com.example.demo.service.*.*(..))")
    public void serviceLayer() {}

    // Before advice — runs before the method
    @Before("serviceLayer()")
    public void logBefore(JoinPoint jp) {
        log.info("CALLING: {}.{}({})",
            jp.getTarget().getClass().getSimpleName(),
            jp.getSignature().getName(),
            Arrays.toString(jp.getArgs()));
    }

    // Around advice — wrap the method, control execution
    @Around("serviceLayer()")
    public Object measureTime(ProceedingJoinPoint pjp) throws Throwable {
        long start = System.currentTimeMillis();
        Object result = pjp.proceed();   // execute the actual method
        long elapsed = System.currentTimeMillis() - start;
        log.info("{} executed in {}ms", pjp.getSignature().getName(), elapsed);
        return result;
    }

    // AfterThrowing — runs only when an exception is thrown
    @AfterThrowing(pointcut = "serviceLayer()", throwing = "ex")
    public void logError(JoinPoint jp, Exception ex) {
        log.error("Exception in {}: {}", jp.getSignature().getName(), ex.getMessage());
    }
}
```

**Common AOP use cases:** logging, execution-time metrics, transaction management, security checks, retry logic, caching.

**Advice types summary:**
| Type | When |
|---|---|
| `@Before` | Before method execution |
| `@After` | After (regardless of outcome) |
| `@AfterReturning` | After successful return |
| `@AfterThrowing` | When exception thrown |
| `@Around` | Full control — before + after |

---

## Q3. What is reactive Spring (WebFlux) and how does Mono/Flux differ from traditional MVC?

**Traditional MVC (Servlet API):** one thread per request — thread is **blocked** waiting for I/O.

**WebFlux (Reactive Streams / Project Reactor):** event-loop model — threads are **never blocked**; callbacks handle I/O completion.

```java
// Traditional MVC (blocking)
@RestController
public class MvcController {
    @GetMapping("/users/{id}")
    public User getUser(@PathVariable Long id) {
        return userService.findById(id);   // thread blocks until DB responds
    }
}

// WebFlux (reactive)
@RestController
public class ReactiveController {

    private final ReactiveUserRepository repo;

    // Mono<T> — 0 or 1 element (like Optional + async)
    @GetMapping("/users/{id}")
    public Mono<User> getUser(@PathVariable Long id) {
        return repo.findById(id)
                   .switchIfEmpty(Mono.error(new NotFoundException("User not found")));
    }

    // Flux<T> — 0 to N elements (like Stream + async)
    @GetMapping("/users")
    public Flux<User> getAllUsers() {
        return repo.findAll().delayElements(Duration.ofMillis(10));  // demo throttling
    }

    // Combining multiple async calls
    @GetMapping("/dashboard/{userId}")
    public Mono<DashboardResponse> dashboard(@PathVariable Long userId) {
        Mono<User> userMono   = repo.findById(userId);
        Mono<List<Order>> ordersMono = orderRepo.findByUserId(userId).collectList();

        return Mono.zip(userMono, ordersMono)
                   .map(tuple -> new DashboardResponse(tuple.getT1(), tuple.getT2()));
    }
}
```

**When to use WebFlux:**
- High-concurrency, I/O-heavy apps (thousands of concurrent connections).
- Streaming responses (Server-Sent Events, WebSocket).
- When downstream services are reactive (R2DBC, reactive MongoDB).

**When to stick with MVC:**
- Standard CRUD over JDBC (R2DBC adds complexity).
- Team is not familiar with reactive programming.
- Debugging stack traces are much easier in MVC.

---

## Q4. How do you add custom Micrometer metrics and distributed tracing?

**Custom metrics with Micrometer:**
```java
@Service
public class OrderService {

    private final MeterRegistry registry;
    private final Counter ordersCreated;
    private final Timer orderProcessingTimer;

    public OrderService(MeterRegistry registry) {
        this.registry = registry;
        this.ordersCreated = Counter.builder("orders.created")
            .description("Total orders created")
            .register(registry);
        this.orderProcessingTimer = Timer.builder("orders.processing.time")
            .description("Time to process an order")
            .register(registry);
    }

    public Order createOrder(OrderRequest req) {
        return orderProcessingTimer.record(() -> {
            Order order = processOrder(req);
            ordersCreated.increment();
            return order;
        });
    }
}
```

**Distributed tracing with Micrometer Tracing (Zipkin):**
```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-brave</artifactId>
</dependency>
<dependency>
    <groupId>io.zipkin.reporter2</groupId>
    <artifactId>zipkin-reporter-brave</artifactId>
</dependency>
```

```yaml
management:
  tracing:
    sampling:
      probability: 1.0   # sample 100% in dev; use 0.1 (10%) in prod
  zipkin:
    tracing:
      endpoint: http://zipkin:9411/api/v2/spans
```

Spring Boot auto-instruments HTTP requests, adding `traceId` and `spanId` to logs automatically.

---

## Q5. How do you implement caching with `@Cacheable`, `@CacheEvict`, and Redis?

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-cache</artifactId>
</dependency>
```

```java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    public RedisCacheConfiguration cacheConfiguration() {
        return RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(10))           // default TTL
            .disableCachingNullValues()
            .serializeValuesWith(
                RedisSerializationContext.SerializationPair
                    .fromSerializer(new GenericJackson2JsonRedisSerializer()));
    }
}
```

```java
@Service
public class ProductService {

    // Cache result; key = method argument
    @Cacheable(value = "products", key = "#id")
    public Product findById(Long id) {
        return repo.findById(id).orElseThrow();
    }

    // Update DB and evict stale cache entry
    @CacheEvict(value = "products", key = "#id")
    @Transactional
    public Product update(Long id, ProductRequest req) {
        Product p = findById(id);
        p.setName(req.name());
        return repo.save(p);
    }

    // Clear all entries in 'products' cache (e.g., bulk import)
    @CacheEvict(value = "products", allEntries = true)
    public void importAll(List<ProductRequest> list) { ... }

    // Update cache instead of evicting (cache-aside put)
    @CachePut(value = "products", key = "#result.id")
    public Product create(ProductRequest req) {
        return repo.save(new Product(req.name(), req.price()));
    }
}
```

---

## Q6. What is Spring Batch and when do you use it?

**Spring Batch** is a framework for processing large volumes of data in batch jobs — with features like: chunk-based processing, retrying failed items, job restart, parallel steps.

```java
@Configuration
public class ImportJobConfig {

    @Bean
    public Job importProductsJob(JobRepository repo, Step importStep) {
        return new JobBuilder("importProductsJob", repo)
            .incrementer(new RunIdIncrementer())
            .start(importStep)
            .build();
    }

    @Bean
    public Step importStep(JobRepository repo, PlatformTransactionManager txMgr,
                            ItemReader<ProductCsv> reader,
                            ItemProcessor<ProductCsv, Product> processor,
                            ItemWriter<Product> writer) {
        return new StepBuilder("importStep", repo)
            .<ProductCsv, Product>chunk(100, txMgr)   // process 100 rows per transaction
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .faultTolerant()
            .skip(Exception.class).skipLimit(10)       // skip up to 10 bad rows
            .build();
    }

    @Bean
    public FlatFileItemReader<ProductCsv> reader() {
        return new FlatFileItemReaderBuilder<ProductCsv>()
            .name("productReader")
            .resource(new ClassPathResource("products.csv"))
            .delimited()
            .names("name", "price")
            .targetType(ProductCsv.class)
            .build();
    }

    @Bean
    public ItemProcessor<ProductCsv, Product> processor() {
        return csv -> new Product(csv.getName(), Double.parseDouble(csv.getPrice()));
    }

    @Bean
    public JpaItemWriter<Product> writer(EntityManagerFactory emf) {
        return new JpaItemWriterBuilder<Product>().entityManagerFactory(emf).build();
    }
}
```

**Use Spring Batch for:** nightly data imports, report generation, ETL pipelines, sending bulk emails, archiving old records.

---

## Challenges

### Challenge 1 — Custom Auto-Configuration Starter

See Q1 above. Key files:
1. `AuditProperties` with `@ConfigurationProperties`.
2. `AuditService` — the bean.
3. `AuditAutoConfiguration` — conditional bean registration.
4. `META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports` — registration.

### Challenge 2 — AOP Logging Aspect for All Service Methods

```java
@Aspect
@Component
public class ServiceLoggingAspect {
    private final Logger log = LoggerFactory.getLogger(this.getClass());

    @Around("execution(* com.example..service.*.*(..))")
    public Object logServiceCall(ProceedingJoinPoint pjp) throws Throwable {
        String method = pjp.getSignature().toShortString();
        log.info("[START] {}", method);
        try {
            Object result = pjp.proceed();
            log.info("[END]   {} returned: {}", method, result);
            return result;
        } catch (Exception e) {
            log.error("[FAIL]  {} threw: {}", method, e.getMessage());
            throw e;
        }
    }
}
```

### Challenge 3 — WebFlux Reactive Endpoint

```java
// build.gradle.kts — replace spring-boot-starter-web with:
// implementation("org.springframework.boot:spring-boot-starter-webflux")

@RestController
@RequestMapping("/reactive/products")
public class ReactiveProductController {

    private final ReactiveProductRepository repo;

    @GetMapping(produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public Flux<Product> streamProducts() {
        return repo.findAll().delayElements(Duration.ofSeconds(1)); // SSE stream
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<Product>> getProduct(@PathVariable Long id) {
        return repo.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

### Challenge 4 — Redis Cache with Eviction Strategy

```yaml
# application.yml
spring:
  data:
    redis:
      host: localhost
      port: 6379

# Per-cache TTL config in CacheConfig bean
# products → 10 min TTL
# search → 2 min TTL
```

```java
@Bean
public RedisCacheManagerBuilderCustomizer redisCacheManagerBuilderCustomizer() {
    return builder -> builder
        .withCacheConfiguration("products",
            RedisCacheConfiguration.defaultCacheConfig().entryTtl(Duration.ofMinutes(10)))
        .withCacheConfiguration("search",
            RedisCacheConfiguration.defaultCacheConfig().entryTtl(Duration.ofMinutes(2)));
}
```
