# Spring Boot — Intermediate Q&A

**Goal:** Master data access, security, testing, and configuration.

---

## Q1. How does Spring Data JPA work — Entity, Repository, JPQL vs native query?

```java
// Entity
@Entity
@Table(name = "orders")
public class Order {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String status;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    // getters/setters...
}

// Repository
public interface OrderRepository extends JpaRepository<Order, Long> {

    // Method name query (Spring Data auto-generates SQL)
    List<Order> findByStatus(String status);

    // JPQL — works with entity/field names (database-agnostic)
    @Query("SELECT o FROM Order o WHERE o.customer.id = :customerId AND o.status = :status")
    List<Order> findByCustomerAndStatus(@Param("customerId") Long customerId,
                                        @Param("status") String status);

    // Projection — return only needed columns
    @Query("SELECT o.id as id, o.status as status FROM Order o WHERE o.customer.id = :cid")
    List<OrderSummary> findSummariesByCustomer(@Param("cid") Long customerId);

    // Native SQL — when you need database-specific features
    @Query(value = "SELECT * FROM orders WHERE status = ?1 LIMIT ?2", nativeQuery = true)
    List<Order> findTopByStatusNative(String status, int limit);
}
```

`@Transactional` — annotate service methods that modify data; Spring wraps the method in a transaction, committing on success and rolling back on exception.

```java
@Service
@Transactional(readOnly = true)   // default for all methods: read-only (hint for optimisation)
public class OrderService {
    @Transactional                 // override: writable transaction
    public Order create(OrderRequest req) { ... }
}
```

---

## Q2. What is the N+1 problem and how do you fix it?

The **N+1 problem**: fetching N entities then issuing 1 extra query per entity to load a lazy relationship — resulting in N+1 total DB queries.

```java
// ❌ N+1 — orders.size() + 1 queries
List<Order> orders = orderRepo.findAll();
orders.forEach(o -> System.out.println(o.getCustomer().getName())); // lazy loads customer per order
```

**Fix 1 — JOIN FETCH (JPQL):**
```java
@Query("SELECT o FROM Order o JOIN FETCH o.customer WHERE o.status = :status")
List<Order> findWithCustomer(@Param("status") String status);
```

**Fix 2 — @EntityGraph:**
```java
@EntityGraph(attributePaths = {"customer", "items"})
@Query("SELECT o FROM Order o WHERE o.status = :status")
List<Order> findWithCustomerAndItems(@Param("status") String status);
```

**Fix 3 — `@BatchSize` (Hibernate) for collections:**
```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 20)   // load 20 collections in one IN query instead of N queries
private List<OrderItem> items;
```

Use **Hibernate statistics** or logs (`spring.jpa.show-sql=true`, `logging.level.org.hibernate.SQL=DEBUG`) to detect N+1 issues.

---

## Q3. What are transaction propagation levels?

Propagation defines what happens when a `@Transactional` method is called from another `@Transactional` method.

```java
@Service
public class PaymentService {

    @Transactional(propagation = Propagation.REQUIRED)       // default: join existing or create new
    public void processPayment(Long orderId) { ... }

    @Transactional(propagation = Propagation.REQUIRES_NEW)   // always start a NEW transaction (suspend current)
    public void logAudit(String action) { ... }             // this commits independently — even if outer rolls back

    @Transactional(propagation = Propagation.NESTED)         // savepoint within current transaction
    public void saveOrderItem(OrderItem item) { ... }

    @Transactional(propagation = Propagation.SUPPORTS)       // use transaction if exists, else non-transactional
    public List<Order> findAll() { ... }

    @Transactional(propagation = Propagation.NOT_SUPPORTED)  // always run without transaction
    public void sendEmail(String to) { ... }
}
```

**Most important:** `REQUIRED` (default) and `REQUIRES_NEW` (for audit logs, notifications that must commit regardless of parent).

---

## Q4. How do Spring profiles work?

Profiles allow different beans/config per environment.

```yaml
# application-dev.yml
spring:
  datasource:
    url: jdbc:h2:mem:devdb
  jpa:
    hibernate.ddl-auto: create-drop

# application-prod.yml
spring:
  datasource:
    url: jdbc:postgresql://${DB_HOST}/proddb
  jpa:
    hibernate.ddl-auto: validate
```

```java
// Bean active only for 'dev' profile
@Configuration
@Profile("dev")
public class DevDataLoader {
    @Bean
    CommandLineRunner seedData(ProductRepository repo) {
        return args -> repo.save(new Product("Test Product", 9.99));
    }
}
```

**Activate profile:**
```bash
java -jar app.jar --spring.profiles.active=prod
# OR via env var
SPRING_PROFILES_ACTIVE=prod java -jar app.jar
```

---

## Q5. How do you handle exceptions globally with `@RestControllerAdvice`?

```java
// Custom exception
public class ResourceNotFoundException extends RuntimeException {
    public ResourceNotFoundException(String message) { super(message); }
}

// Error response DTO
public record ErrorResponse(int status, String message, Instant timestamp) {}

// Global handler
@RestControllerAdvice
public class GlobalExceptionHandler {

    @ExceptionHandler(ResourceNotFoundException.class)
    public ResponseEntity<ErrorResponse> handleNotFound(ResourceNotFoundException ex) {
        return ResponseEntity.status(404)
            .body(new ErrorResponse(404, ex.getMessage(), Instant.now()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Map<String, String>> handleValidation(MethodArgumentNotValidException ex) {
        var errors = ex.getBindingResult().getFieldErrors().stream()
            .collect(Collectors.toMap(
                FieldError::getField,
                fe -> Objects.requireNonNullElse(fe.getDefaultMessage(), "Invalid")
            ));
        return ResponseEntity.badRequest().body(errors);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ErrorResponse> handleAll(Exception ex) {
        return ResponseEntity.status(500)
            .body(new ErrorResponse(500, "Internal server error", Instant.now()));
    }
}
```

---

## Q6. How do you implement JWT authentication with Spring Security?

```java
// SecurityConfig.java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    private final JwtAuthFilter jwtAuthFilter;

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/auth/**", "/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .addFilterBefore(jwtAuthFilter, UsernamePasswordAuthenticationFilter.class)
            .build();
    }

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}

// JwtAuthFilter.java
@Component
public class JwtAuthFilter extends OncePerRequestFilter {
    private final JwtService jwtService;
    private final UserDetailsService userDetailsService;

    @Override
    protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res,
                                    FilterChain chain) throws IOException, ServletException {
        String authHeader = req.getHeader("Authorization");
        if (authHeader == null || !authHeader.startsWith("Bearer ")) {
            chain.doFilter(req, res);
            return;
        }
        String token = authHeader.substring(7);
        String username = jwtService.extractUsername(token);

        if (username != null && SecurityContextHolder.getContext().getAuthentication() == null) {
            UserDetails userDetails = userDetailsService.loadUserByUsername(username);
            if (jwtService.isTokenValid(token, userDetails)) {
                var authToken = new UsernamePasswordAuthenticationToken(
                    userDetails, null, userDetails.getAuthorities());
                authToken.setDetails(new WebAuthenticationDetailsSource().buildDetails(req));
                SecurityContextHolder.getContext().setAuthentication(authToken);
            }
        }
        chain.doFilter(req, res);
    }
}
```

---

## Q7. How does Spring Boot Actuator work with Prometheus?

```yaml
# application.yml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      show-details: always
  metrics:
    export:
      prometheus:
        enabled: true
```

```xml
<!-- pom.xml -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

**Endpoints:**
- `GET /actuator/health` — liveness/readiness
- `GET /actuator/metrics` — list all metric names
- `GET /actuator/metrics/jvm.memory.used` — metric detail
- `GET /actuator/prometheus` — Prometheus scrape endpoint

---

## Q8. What is the difference between `@WebMvcTest`, `@DataJpaTest`, and `@SpringBootTest`?

| Annotation | Loads | Use for |
|---|---|---|
| `@WebMvcTest` | Only web layer (controllers, filters) | Testing controllers without DB |
| `@DataJpaTest` | Only JPA layer (entities, repositories) | Testing repositories with H2 |
| `@SpringBootTest` | Full application context | Integration tests |

```java
// Controller test with @WebMvcTest
@WebMvcTest(ProductController.class)
class ProductControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    ProductService service;   // mock the service — no DB needed

    @Test
    void getProduct_returnsOk() throws Exception {
        when(service.findById(1L)).thenReturn(new Product(1L, "Apple", 0.99));

        mvc.perform(get("/api/products/1"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.name").value("Apple"));
    }
}

// Repository test with @DataJpaTest
@DataJpaTest
class OrderRepositoryTest {
    @Autowired
    OrderRepository repo;

    @Test
    void findByStatus_returnsMatchingOrders() {
        repo.save(new Order("PENDING"));
        repo.save(new Order("SHIPPED"));
        assertThat(repo.findByStatus("PENDING")).hasSize(1);
    }
}
```

---

## Challenges

### Challenge — Full CRUD with Spring Data JPA + H2, JWT security, global exception handler, `@WebMvcTest`

**H2 test config:**
```yaml
# src/test/resources/application-test.yml
spring:
  datasource:
    url: jdbc:h2:mem:testdb;DB_CLOSE_DELAY=-1
    driver-class-name: org.h2.Driver
  jpa:
    hibernate.ddl-auto: create-drop
```

**Integration test:**
```java
@SpringBootTest(webEnvironment = WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class ProductIntegrationTest {
    @Autowired
    TestRestTemplate restTemplate;

    @Test
    void createAndFetchProduct() {
        var req  = new ProductRequest("Laptop", 999.99);
        var resp = restTemplate.postForEntity("/api/products", req, Product.class);

        assertThat(resp.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(resp.getBody()).isNotNull();

        var fetch = restTemplate.getForEntity(
            "/api/products/" + resp.getBody().getId(), Product.class);
        assertThat(fetch.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(fetch.getBody().getName()).isEqualTo("Laptop");
    }
}
```
