"""
Topic Syllabus & Semi-Adaptive Control Helpers for InterviewAI.

Provides:
- Role/domain-scoped topic banks with diverse question styles
  (conceptual, definition, technical, practical, scenario, problem_solving)
- Difficulty-aware question selection without repetition
- Similarity checking to prevent exact or rephrased duplicate questions
- Follow-up budget & topic-switching helpers (strictly max 2 follow-ups per topic)
"""

from difflib import SequenceMatcher
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

MAX_FOLLOWUPS_PER_TOPIC = 2

QUESTION_STYLES: Tuple[str, ...] = (
    "conceptual",
    "definition",
    "technical",
    "practical",
    "scenario",
    "problem_solving",
)

STYLE_DESCRIPTIONS: Dict[str, str] = {
    "conceptual": "a conceptual question testing core understanding and why a concept works",
    "definition": "a concise definition-based question comparing or explaining a core term",
    "technical": "a technical question testing internals, complexity, mechanics, or architecture",
    "practical": "a practical implementation question about how to build or apply it in code/systems",
    "scenario": "a real-world scenario-based question asking how to handle a production situation",
    "problem_solving": "a problem-solving question asking for an algorithmic or analytical approach",
}

_STOP_WORDS = {
    "the", "a", "an", "is", "are", "was", "were", "what", "how", "why", "when", "where",
    "which", "who", "can", "you", "your", "me", "explain", "describe", "tell", "about",
    "between", "difference", "with", "for", "and", "or", "in", "on", "of", "to", "from",
    "by", "that", "this", "do", "does", "would", "could", "should", "have", "has", "used",
    "use", "using", "into", "it", "its", "their", "give", "an", "example", "please",
}

# Short helper for building concise syllabus entries.
def _q(style: str, text: str) -> Dict[str, str]:
    return {"style": style, "text": text}


def _topic(name: str, easy: List[Dict[str, str]], medium: List[Dict[str, str]], hard: List[Dict[str, str]]) -> Dict[str, Any]:
    return {
        "topic": name,
        "questions": {
            "easy": easy,
            "medium": medium,
            "hard": hard,
        },
    }


# ── Domain & Role Syllabus Bank ──────────────────────────────────────────────
# Every topic supports easy, medium, and hard levels with varied question styles.

DOMAIN_SYLLABUS: Dict[str, List[Dict[str, Any]]] = {
    "software_engineer": [
        _topic(
            "Stack & Queue",
            [
                _q("definition", "What is the difference between a Stack and a Queue, and what order does each follow?"),
                _q("conceptual", "Give one real-world use case for a Stack and one for a Queue in software systems."),
            ],
            [
                _q("technical", "What are the time and space complexities of Push, Pop, Enqueue, and Dequeue using arrays vs linked lists?"),
                _q("problem_solving", "How would you implement a Queue using two Stacks, and what is the amortized time complexity?"),
            ],
            [
                _q("scenario", "A browser needs instant back/forward navigation and a fair task scheduler. Which data structures fit each and why?"),
                _q("practical", "How would you design a circular queue with fixed capacity so no array slots are wasted?"),
            ],
        ),
        _topic(
            "Arrays & Linked Lists",
            [
                _q("definition", "What is the key structural difference between an Array and a Linked List in memory?"),
                _q("conceptual", "Why is random access fast in an Array but slow in a Linked List?"),
            ],
            [
                _q("practical", "When would you prefer a Doubly Linked List over a dynamic array in a real application?"),
                _q("problem_solving", "How would you detect a cycle in a singly linked list using constant extra space?"),
            ],
            [
                _q("technical", "How does CPU cache locality affect iterating over an Array compared to a Linked List?"),
                _q("problem_solving", "How would you reverse a linked list in groups of k nodes with O(1) auxiliary space?"),
            ],
        ),
        _topic(
            "Hashing",
            [
                _q("definition", "What is Hashing, and how does a Hash Table map keys to values?"),
                _q("conceptual", "What is a hash collision, and why does it happen even with a good hash function?"),
            ],
            [
                _q("technical", "Compare chaining and open addressing for resolving collisions in a Hash Table."),
                _q("problem_solving", "How would you find the first non-repeating character in a string in O(n) time?"),
            ],
            [
                _q("scenario", "Your Hash Table lookup slows down unexpectedly under heavy writes. What causes this and how does resizing fix it?"),
                _q("technical", "What makes a hash function suitable for distributed systems like consistent hashing?"),
            ],
        ),
        _topic(
            "Searching & Sorting",
            [
                _q("definition", "What is Binary Search, what is its prerequisite, and what is its time complexity?"),
                _q("conceptual", "Explain the difference between stable and unstable sorting algorithms with an example."),
            ],
            [
                _q("technical", "Compare Merge Sort and Quick Sort in terms of worst-case time, space complexity, and stability."),
                _q("problem_solving", "How would you search for a target element in a rotated sorted array in O(log n) time?"),
            ],
            [
                _q("scenario", "You need to sort a 50 GB file on a machine with 4 GB of RAM. Which sorting strategy would you choose and why?"),
                _q("problem_solving", "Given an array of n-1 distinct integers from 1 to n, how do you find the missing number in O(n) time and O(1) space?"),
            ],
        ),
        _topic(
            "Object-Oriented Programming",
            [
                _q("definition", "What is Object-Oriented Programming, and what are its four core pillars?"),
                _q("conceptual", "Explain the difference between Encapsulation and Abstraction using a simple example."),
            ],
            [
                _q("technical", "How does method overloading differ from method overriding in OOP?"),
                _q("practical", "Why is composition often favored over inheritance when designing extensible classes?"),
            ],
            [
                _q("scenario", "A notification class keeps growing every time you add email, SMS, or push channels. How would you refactor it using OOP principles?"),
                _q("technical", "Explain the Liskov Substitution Principle and give an example where subclassing violates it."),
            ],
        ),
        _topic(
            "Trees & Graphs",
            [
                _q("definition", "What is the difference between a Tree and a Graph data structure?"),
                _q("conceptual", "Compare Breadth-First Search (BFS) and Depth-First Search (DFS) for traversing a graph."),
            ],
            [
                _q("technical", "What property defines a Binary Search Tree, and when does its lookup degrade to O(n)?"),
                _q("problem_solving", "How would you find the shortest path between two nodes in an unweighted graph?"),
            ],
            [
                _q("scenario", "You need to resolve build dependencies across 10,000 packages and detect circular imports. Which algorithm solves this?"),
                _q("technical", "Why do databases prefer B-Trees over balanced binary trees like AVL trees for disk storage?"),
            ],
        ),
        _topic(
            "Databases & SQL",
            [
                _q("definition", "What are ACID properties in a relational database?"),
                _q("conceptual", "What is the difference between a Primary Key, Foreign Key, and Unique Key in SQL?"),
            ],
            [
                _q("practical", "Explain the difference between INNER JOIN and LEFT JOIN with a simple table example."),
                _q("technical", "How does database indexing speed up reads, and what trade-off does it introduce for writes?"),
            ],
            [
                _q("scenario", "A checkout query occasionally allows two users to buy the last item in stock. How would you prevent this race condition in SQL?"),
                _q("technical", "Compare database isolation levels and explain which anomalies each prevents."),
            ],
        ),
        _topic(
            "Operating Systems",
            [
                _q("definition", "What is the difference between a Process and a Thread in an operating system?"),
                _q("conceptual", "What is a Deadlock, and what are the four conditions needed for one to happen?"),
            ],
            [
                _q("technical", "How does Virtual Memory and Paging allow programs larger than physical RAM to run?"),
                _q("conceptual", "Compare Mutexes and Semaphores and explain when you would use each."),
            ],
            [
                _q("scenario", "A server's CPU is 100% busy but throughput suddenly collapses due to swapping. What is happening and how do you diagnose it?"),
                _q("technical", "Explain what happens step by step during a context switch between two processes."),
            ],
        ),
        _topic(
            "Computer Networks",
            [
                _q("definition", "What is the difference between TCP and UDP, and when would you choose UDP?"),
                _q("conceptual", "What happens at a high level when you type a URL into a browser and press Enter?"),
            ],
            [
                _q("technical", "Explain the difference between HTTP/1.1, HTTP/2, and HTTPS in terms of performance and security."),
                _q("conceptual", "What is the purpose of DNS, and how does DNS caching improve latency?"),
            ],
            [
                _q("scenario", "Users report intermittent timeouts when connecting to your API across regions. How would you isolate whether it is DNS, TLS, or network latency?"),
                _q("technical", "Explain how TCP's three-way handshake and congestion control keep connections reliable."),
            ],
        ),
        _topic(
            "System Design",
            [
                _q("conceptual", "What is the difference between horizontal scaling and vertical scaling?"),
                _q("definition", "What is a load balancer, and what role does it play in a web architecture?"),
            ],
            [
                _q("practical", "How would you design a basic rate limiter for a public REST API?"),
                _q("scenario", "Your API reads are 100x heavier than writes and the database is saturated. What caching strategy would you add first?"),
            ],
            [
                _q("scenario", "How would you design a URL shortener that handles millions of reads per day with low latency?"),
                _q("technical", "Explain the CAP theorem and how it shapes trade-offs in distributed databases."),
            ],
        ),
        _topic(
            "Recursion & Dynamic Programming",
            [
                _q("definition", "What is Recursion, and why is a base case mandatory?"),
                _q("conceptual", "What is the difference between Recursion and Iteration in terms of memory usage?"),
            ],
            [
                _q("technical", "What two properties make a problem suitable for Dynamic Programming?"),
                _q("problem_solving", "Compare top-down memoization with bottom-up tabulation using the Fibonacci sequence."),
            ],
            [
                _q("problem_solving", "How would you optimize the space complexity of a classic 2D dynamic programming table?"),
                _q("scenario", "A recursive production parser occasionally crashes with a stack overflow on deeply nested inputs. How would you fix it?"),
            ],
        ),
    ],

    "frontend": [
        _topic(
            "React Rendering & Virtual DOM",
            [
                _q("definition", "What is the Virtual DOM in React, and how does it relate to the real browser DOM?"),
                _q("conceptual", "Why is the key prop important when rendering lists in React?"),
            ],
            [
                _q("technical", "How does React reconciliation decide whether to reuse or unmount a component?"),
                _q("practical", "Why should you avoid mutating state directly in React?"),
            ],
            [
                _q("scenario", "A dashboard table with 2,000 rows freezes on every filter keystroke. How would you diagnose and optimize rendering?"),
                _q("technical", "How does React Fiber prioritize urgent updates like typing over background renders?"),
            ],
        ),
        _topic(
            "React Hooks & Lifecycle",
            [
                _q("definition", "What are the Rules of Hooks in React, and why do they exist?"),
                _q("conceptual", "When does useEffect run, and why do we return a cleanup function from it?"),
            ],
            [
                _q("technical", "What is the difference between useEffect, useLayoutEffect, and useRef?"),
                _q("practical", "How do stale closures happen inside useEffect, and how do you fix them?"),
            ],
            [
                _q("scenario", "A search input fires API requests and older slower responses overwrite newer results. How would you fix this in React?"),
                _q("practical", "When would you choose useMemo or useCallback, and when can they actually hurt performance?"),
            ],
        ),
        _topic(
            "JavaScript Event Loop & Async",
            [
                _q("definition", "What is the difference between synchronous and asynchronous execution in JavaScript?"),
                _q("conceptual", "Explain how a Promise differs from a traditional callback function."),
            ],
            [
                _q("technical", "How does the JavaScript event loop prioritize microtasks like Promises over macrotasks like setTimeout?"),
                _q("problem_solving", "How would you run five API requests in parallel and still handle individual failures safely?"),
            ],
            [
                _q("scenario", "A heavy JSON parsing loop blocks button clicks and animations in the browser. How would you keep the UI responsive?"),
                _q("technical", "Explain how memory leaks happen with event listeners or timers in single-page apps and how to detect them."),
            ],
        ),
        _topic(
            "State Management",
            [
                _q("conceptual", "How do you decide whether state should stay local in a component or be lifted to a parent?"),
                _q("definition", "What is prop drilling, and how can you avoid it?"),
            ],
            [
                _q("practical", "Compare React Context API with external stores like Redux or Zustand for frequently changing state."),
                _q("technical", "How do you separate server state from UI state in a frontend architecture?"),
            ],
            [
                _q("scenario", "Updating a single notification badge re-renders your entire app tree via Context. How would you restructure the state?"),
                _q("practical", "How would you design optimistic UI updates with safe rollback when an API call fails?"),
            ],
        ),
        _topic(
            "CSS Layout & Accessibility",
            [
                _q("definition", "What is the difference between CSS Flexbox and CSS Grid?"),
                _q("conceptual", "What does semantic HTML mean, and why does it matter for accessibility?"),
            ],
            [
                _q("practical", "How would you ensure a custom modal dialog is fully accessible for keyboard and screen-reader users?"),
                _q("technical", "Explain CSS specificity and how stacking contexts affect z-index."),
            ],
            [
                _q("scenario", "A responsive layout looks sharp on desktop but overflows horizontally on narrow mobile screens. How do you debug and prevent it?"),
                _q("technical", "Which CSS properties trigger layout reflow versus composite-only animations?"),
            ],
        ),
        _topic(
            "Web Performance & Core Web Vitals",
            [
                _q("definition", "What are Core Web Vitals such as LCP, CLS, and INP?"),
                _q("conceptual", "What is code splitting and lazy loading, and how do they help page load speed?"),
            ],
            [
                _q("practical", "How do you prevent Cumulative Layout Shift (CLS) caused by images and dynamic banners?"),
                _q("technical", "Walk through the browser Critical Rendering Path from HTML download to first paint."),
            ],
            [
                _q("scenario", "Your app's initial JavaScript bundle grew to 3 MB and Time to Interactive is poor. What steps would you take first?"),
                _q("practical", "How do browser caching headers and ETags reduce repeat network payloads?"),
            ],
        ),
        _topic(
            "Web Security & TypeScript",
            [
                _q("definition", "What is Cross-Site Scripting (XSS), and how does React help prevent it by default?"),
                _q("conceptual", "What is the difference between a TypeScript interface and a type alias?"),
            ],
            [
                _q("technical", "What is CORS, and why do browsers send an OPTIONS preflight request?"),
                _q("practical", "Where should authentication tokens be stored on the client to minimize XSS and CSRF risks?"),
            ],
            [
                _q("scenario", "A third-party script needs to load safely on your checkout page. What CSP and security controls would you apply?"),
                _q("technical", "How do discriminated unions in TypeScript eliminate invalid UI states in complex forms?"),
            ],
        ),
    ],

    "backend": [
        _topic(
            "REST API Design",
            [
                _q("definition", "What is a RESTful API, and what are the main HTTP methods used in CRUD operations?"),
                _q("conceptual", "What does HTTP idempotency mean, and which methods are idempotent?"),
            ],
            [
                _q("practical", "How do you design pagination, filtering, and consistent error responses for a list endpoint?"),
                _q("technical", "How do you version a public API without breaking existing mobile or web clients?"),
            ],
            [
                _q("scenario", "A client retries a payment POST request after a network timeout. How do you make the endpoint safe against duplicate charges?"),
                _q("technical", "Compare REST, GraphQL, and gRPC for internal microservice communication."),
            ],
        ),
        _topic(
            "Authentication & Authorization",
            [
                _q("definition", "What is the difference between Authentication and Authorization?"),
                _q("conceptual", "How does a JWT (JSON Web Token) differ from a server-side session?"),
            ],
            [
                _q("technical", "Why should passwords be hashed with bcrypt or Argon2 instead of SHA-256?"),
                _q("practical", "How do you implement role-based access control (RBAC) cleanly across API endpoints?"),
            ],
            [
                _q("scenario", "A user reports their device was stolen. How do you revoke their access immediately when using JWT authentication?"),
                _q("technical", "How do short-lived access tokens and refresh token rotation limit blast radius?"),
            ],
        ),
        _topic(
            "Databases & Indexing",
            [
                _q("definition", "What is the difference between SQL and NoSQL databases?"),
                _q("conceptual", "What is a database transaction, and why do we use commit and rollback?"),
            ],
            [
                _q("practical", "How do you diagnose and fix a slow SQL query using EXPLAIN?"),
                _q("technical", "What is the N+1 query problem, and how do you eliminate it?"),
            ],
            [
                _q("scenario", "You must change a column type on a 100-million-row table without downtime. How do you execute the migration?"),
                _q("technical", "Compare optimistic locking and pessimistic locking under high write contention."),
            ],
        ),
        _topic(
            "Caching & Performance",
            [
                _q("definition", "What is caching, and what does a cache hit versus a cache miss mean?"),
                _q("conceptual", "Compare cache-aside and write-through caching strategies."),
            ],
            [
                _q("practical", "How do you choose TTLs and handle cache invalidation when underlying data updates?"),
                _q("technical", "What is a cache stampede (thundering herd), and how do you prevent it?"),
            ],
            [
                _q("scenario", "Your Redis cache crashes during peak traffic and all requests hit Postgres directly. How do you protect the database?"),
                _q("technical", "Which Redis eviction policies suit session data versus analytics cache?"),
            ],
        ),
        _topic(
            "Concurrency & Async I/O",
            [
                _q("conceptual", "What is the difference between I/O-bound and CPU-bound backend workloads?"),
                _q("definition", "What is a race condition in concurrent server code?"),
            ],
            [
                _q("technical", "How does async/await improve concurrency without spawning a thread per request?"),
                _q("practical", "Why is database connection pooling critical in a high-concurrency API?"),
            ],
            [
                _q("scenario", "Two background workers pick up and process the same job from a queue. How do you guarantee at-most-once execution?"),
                _q("technical", "Explain backpressure and why unbounded task queues can crash a backend service."),
            ],
        ),
        _topic(
            "Microservices & Messaging",
            [
                _q("definition", "What is the difference between a Monolithic architecture and Microservices?"),
                _q("conceptual", "When should two services communicate asynchronously via a message queue instead of HTTP?"),
            ],
            [
                _q("practical", "What is a dead-letter queue (DLQ), and how do you use it with retries?"),
                _q("technical", "How does a circuit breaker prevent cascading failures across distributed services?"),
            ],
            [
                _q("scenario", "An order service updates its DB but fails to publish an event to the email service. How do you keep them consistent?"),
                _q("technical", "Compare the Saga pattern with Two-Phase Commit (2PC) for distributed transactions."),
            ],
        ),
        _topic(
            "Observability & Reliability",
            [
                _q("definition", "What are the three pillars of observability: logs, metrics, and traces?"),
                _q("conceptual", "What is the difference between liveness and readiness health checks?"),
            ],
            [
                _q("practical", "How do you use correlation IDs to debug a single failing request across multiple services?"),
                _q("technical", "Why are p95 and p99 latency metrics more useful than average latency?"),
            ],
            [
                _q("scenario", "Error rates spike from 0.1% to 12% right after a release. Walk through your incident triage and rollback steps."),
                _q("practical", "How do graceful shutdowns prevent dropped requests during deployments?"),
            ],
        ),
    ],

    "full_stack": [
        _topic(
            "Full-Stack Architecture & Request Flow",
            [
                _q("conceptual", "Trace what happens end-to-end when a user submits a login form on a web app."),
                _q("definition", "What is the separation of concerns between frontend, backend API, and database layers?"),
            ],
            [
                _q("practical", "How do you keep request/response contracts synchronized between frontend and backend teams?"),
                _q("technical", "Compare server-side rendering (SSR) and client-side rendering (CSR) trade-offs."),
            ],
            [
                _q("scenario", "A page takes 4 seconds to load after login. How do you isolate whether the bottleneck is frontend, API, or database?"),
                _q("practical", "How would you implement real-time updates across multiple open browser tabs for a collaborative app?"),
            ],
        ),
        _topic(
            "APIs & Security",
            [
                _q("definition", "What are SQL Injection, XSS, and CSRF in web applications?"),
                _q("conceptual", "Why should validation happen on both the client and the server?"),
            ],
            [
                _q("practical", "How do you design secure file uploads in a full-stack web application?"),
                _q("technical", "Explain how CORS works and how preflight OPTIONS requests protect browser users."),
            ],
            [
                _q("scenario", "Users share links containing sensitive IDs and access other users' records. What security flaw is this and how do you fix it?"),
                _q("technical", "Compare cookie-based sessions with bearer JWTs across CSRF and XSS trade-offs."),
            ],
        ),
        _topic(
            "Database Design & Migrations",
            [
                _q("definition", "What is database normalization, and why do we normalize relational tables?"),
                _q("conceptual", "When might intentional denormalization make sense in a full-stack app?"),
            ],
            [
                _q("practical", "How do you structure database migrations cleanly across dev, staging, and production?"),
                _q("technical", "How do indexes affect both read speed and write overhead?"),
            ],
            [
                _q("scenario", "You need to rename a widely used API field and database column without breaking active clients. Walk through your rollout plan."),
                _q("technical", "When would you pair a relational database with a document store or Redis in one application?"),
            ],
        ),
        _topic(
            "Frontend State & Performance",
            [
                _q("definition", "What is the difference between local component state and global application state?"),
                _q("conceptual", "How do code splitting and lazy loading improve perceived load time?"),
            ],
            [
                _q("practical", "How do you handle loading, empty, and error states consistently across data-fetching screens?"),
                _q("technical", "How does debouncing or throttling prevent unnecessary API calls?"),
            ],
            [
                _q("scenario", "Users complain that a multi-step form loses unsaved progress on refresh or flaky networks. How would you redesign it?"),
                _q("technical", "Explain how caching stale-while-revalidate improves UX in full-stack apps."),
            ],
        ),
        _topic(
            "Deployment & CI/CD",
            [
                _q("definition", "What is a CI/CD pipeline, and what checks belong before deploying to production?"),
                _q("conceptual", "Why should secrets and API keys live in environment configuration rather than source code?"),
            ],
            [
                _q("practical", "Compare blue-green deployment and canary releases for rolling out a new version."),
                _q("technical", "How do Docker containers make local development and production environments consistent?"),
            ],
            [
                _q("scenario", "A frontend deploy ships ahead of a matching backend deploy and breaks checkout. How do you prevent version skew?"),
                _q("practical", "What automated tests give you the highest confidence before merging a full-stack pull request?"),
            ],
        ),
    ],

    "data_analyst": [
        _topic(
            "Data Quality & Cleaning",
            [
                _q("definition", "What are the main types of data quality issues you check in a raw dataset?"),
                _q("conceptual", "What is the difference between dropping missing values and imputing them?"),
            ],
            [
                _q("practical", "How would you check a sales dataset for missing values, duplicate orders, and invalid dates before reporting revenue?"),
                _q("technical", "Explain how the IQR (Interquartile Range) method detects numerical outliers."),
            ],
            [
                _q("scenario", "Your dashboard suddenly shows a 40% drop in daily active users after an app update. How do you investigate whether it is real or a tracking bug?"),
                _q("practical", "How would you build an automated data validation checklist before publishing a weekly executive report?"),
            ],
        ),
        _topic(
            "SQL Querying & Joins",
            [
                _q("definition", "Explain the difference between INNER JOIN, LEFT JOIN, and FULL OUTER JOIN."),
                _q("conceptual", "What is the difference between WHERE and HAVING clauses in SQL?"),
            ],
            [
                _q("practical", "Explain the difference between Aggregate and Scalar functions in SQL with one example of each."),
                _q("problem_solving", "How would you write a SQL query to find duplicate email addresses in a customers table?"),
            ],
            [
                _q("problem_solving", "How do you write a SQL query to find the 2nd highest salary per department using window functions?"),
                _q("technical", "Compare RANK, DENSE_RANK, and ROW_NUMBER and explain when each returns different results."),
            ],
        ),
        _topic(
            "Excel & Spreadsheets",
            [
                _q("definition", "What is a Pivot Table in Excel, and when do you use it?"),
                _q("conceptual", "What is the difference between absolute and relative cell references in formulas?"),
            ],
            [
                _q("practical", "Compare VLOOKUP with INDEX/MATCH or XLOOKUP in terms of flexibility and errors."),
                _q("technical", "How does Power Query automate recurring data cleaning steps in Excel?"),
            ],
            [
                _q("scenario", "A monthly Excel workbook with 200,000 rows becomes too slow and error-prone. How would you modernize the workflow?"),
                _q("practical", "How do you audit a stakeholder's spreadsheet for hidden formula bugs or mismatched totals?"),
            ],
        ),
        _topic(
            "Data Visualization & BI",
            [
                _q("conceptual", "How do you choose between a bar chart, line chart, scatter plot, and pie chart?"),
                _q("definition", "What is the difference between a dimension and a measure in BI tools like Power BI or Tableau?"),
            ],
            [
                _q("practical", "How do you implement Row-Level Security (RLS) in Power BI for regional managers?"),
                _q("technical", "What is the difference between a Star Schema and a Snowflake Schema in BI data modeling?"),
            ],
            [
                _q("scenario", "An executive dashboard has 18 charts and leaders still ask basic questions every Monday. How would you redesign it?"),
                _q("practical", "Compare Power BI and Tableau trade-offs when recommending a tool for an enterprise team."),
            ],
        ),
        _topic(
            "Statistics Fundamentals",
            [
                _q("definition", "When should you report the median instead of the mean for a dataset?"),
                _q("conceptual", "Explain why correlation does not imply causation with a business example."),
            ],
            [
                _q("technical", "What is a p-value in hypothesis testing, and what is a common misinterpretation of it?"),
                _q("practical", "What is sampling bias, and how can it distort a customer survey?"),
            ],
            [
                _q("scenario", "Conversion rate rose on desktop and mobile separately, yet dropped overall. What paradox explains this and how do you communicate it?"),
                _q("technical", "How would you decide the sample size and duration for an A/B test?"),
            ],
        ),
        _topic(
            "KPIs & Business Storytelling",
            [
                _q("definition", "What makes a KPI actionable compared to a vanity metric?"),
                _q("conceptual", "How do you tailor an analysis presentation differently for engineers versus business executives?"),
            ],
            [
                _q("scenario", "Marketing asks you to prove a campaign worked, but sales actually stayed flat. How do you structure your findings?"),
                _q("practical", "Which three metrics would you track for a subscription product to diagnose churn?"),
            ],
            [
                _q("scenario", "Two teams define 'active customer' differently and report conflicting revenue numbers. How do you resolve it?"),
                _q("practical", "How do you quantify business impact when recommending a process change from your analysis?"),
            ],
        ),
    ],

    "tcs_data_analyst": [
        _topic(
            "TCS Analytical Toolkit",
            [_q("conceptual", "Can you describe your analytical toolkit with MS Excel, SQL, and Python for data analysis and enterprise reporting?")],
            [_q("practical", "How would you combine Excel, SQL, and Power BI in an end-to-end monthly client reporting workflow?")],
            [_q("scenario", "An enterprise client sends fragmented CSV and SQL exports every morning. How do you automate validation and reporting?")],
        ),
        _topic(
            "SAP MM & Enterprise ERP",
            [_q("definition", "What is SAP MM and what are its main functions in enterprise procurement and inventory management?")],
            [_q("conceptual", "How does SAP MM integrate with finance and warehouse operations during purchasing?")],
            [_q("scenario", "Inventory counts in SAP MM repeatedly drift from physical warehouse counts. How would you investigate the discrepancy?")],
        ),
        _topic(
            "Procurement Lifecycle (PR vs PO)",
            [_q("definition", "What is the difference between a Purchase Requisition (PR) and a Purchase Order (PO) in enterprise business systems?")],
            [_q("conceptual", "Who creates a PR versus a PO, and why does separating them strengthen internal controls?")],
            [_q("scenario", "You discover several POs created without matching approved PRs. What audit checks and metrics would you report?")],
        ),
        _topic(
            "3-Way Matching & Procurement Audit",
            [_q("definition", "What is the difference between a Purchase Order (PO) and a Goods Receipt (GR), and how does 3-way matching prevent invoice discrepancies?")],
            [_q("practical", "Which fields must align across a PO, GR, and vendor invoice during 3-way matching?")],
            [_q("scenario", "A vendor invoice bills for 100 units while the Goods Receipt records only 85. How would you flag and report the exception?")],
        ),
        _topic(
            "Data Classifications",
            [_q("definition", "What is data and what are its main classifications: Structured, Semi-structured, and Unstructured?")],
            [_q("practical", "Give enterprise examples of structured, semi-structured, and unstructured data and how analysts store each.")],
            [_q("scenario", "You must combine relational ERP orders with JSON logs and PDF invoices in one analytics pipeline. How would you approach it?")],
        ),
        _topic(
            "SQL Functions & Query Design",
            [_q("definition", "Explain the difference between Aggregate and Scalar functions in SQL with a simple example.")],
            [_q("practical", "How do you combine a scalar function and an aggregate function in a single SQL query?")],
            [_q("problem_solving", "Write the logic for finding the 2nd highest salary from an Employee table without using LIMIT or TOP.")],
        ),
        _topic(
            "Power BI vs Tableau",
            [_q("definition", "What is the difference between Power BI and Tableau: key advantages and limitations of both?")],
            [_q("practical", "How do you decide whether Power BI or Tableau better fits a Microsoft-heavy enterprise client?")],
            [_q("scenario", "A Power BI dashboard refreshes too slowly on millions of rows. What modeling changes would you apply?")],
        ),
        _topic(
            "Power BI Row-Level Security",
            [_q("definition", "What is Row-Level Security (RLS) in Power BI and why do enterprises rely on it?")],
            [_q("practical", "How do you implement Dynamic RLS using USERPRINCIPALNAME() in Power BI?")],
            [_q("scenario", "A manager claims they can still see another region's sales figures in Power BI. How do you test and fix the RLS role?")],
        ),
        _topic(
            "SQL Joins & Constraints",
            [_q("definition", "Explain SQL Constraints such as Primary Key, Foreign Key, and Unique Key.")],
            [_q("practical", "Compare INNER, LEFT, RIGHT, and FULL OUTER joins with a practical example.")],
            [_q("problem_solving", "A JOIN unexpectedly doubles the total revenue sum in your report. What caused the fan-out and how do you fix it?")],
        ),
        _topic(
            "Data Cleaning in Pandas",
            [_q("conceptual", "How do you inspect a new dataset in Python Pandas for missing values and duplicate rows?")],
            [_q("practical", "How do you detect and handle outliers using the Interquartile Range (IQR) method in Pandas?")],
            [_q("scenario", "Cleaning drops 18% of transaction rows unexpectedly. How do you validate your cleaning rules before reporting?")],
        ),
    ],

    "data_science": [
        _topic(
            "Bias-Variance Tradeoff",
            [
                _q("definition", "What is the bias-variance tradeoff in machine learning?"),
                _q("conceptual", "What is the difference between underfitting and overfitting?"),
            ],
            [
                _q("practical", "How do you diagnose whether a model suffers from high bias or high variance?"),
                _q("technical", "How do bagging and boosting affect bias and variance differently?"),
            ],
            [
                _q("scenario", "Your model achieves 99% training accuracy but 68% validation accuracy. Walk through your debugging steps."),
                _q("technical", "Explain how cross-validation helps estimate generalization error reliably."),
            ],
        ),
        _topic(
            "Model Evaluation Metrics",
            [
                _q("definition", "Explain the difference between Precision, Recall, and F1 Score."),
                _q("conceptual", "Why can accuracy be misleading on an imbalanced classification dataset?"),
            ],
            [
                _q("practical", "In fraud detection versus spam filtering, would you optimize for precision or recall and why?"),
                _q("technical", "Compare ROC-AUC and Precision-Recall AUC for skewed class distributions."),
            ],
            [
                _q("scenario", "Stakeholders care about minimizing financial loss rather than F1. How do you tune the decision threshold?"),
                _q("technical", "Compare MAE, MSE, and RMSE for regression when outliers are present."),
            ],
        ),
        _topic(
            "Optimization & Regularization",
            [
                _q("definition", "What is gradient descent, and what role does the learning rate play?"),
                _q("conceptual", "What is the difference between L1 (Lasso) and L2 (Ridge) regularization?"),
            ],
            [
                _q("technical", "Compare batch, mini-batch, and stochastic gradient descent."),
                _q("practical", "Why does feature scaling matter for gradient descent and KNN but not decision trees?"),
            ],
            [
                _q("scenario", "Training loss oscillates wildly instead of converging. What causes this and how do you fix it?"),
                _q("technical", "Why does L1 regularization produce sparse weights while L2 shrinks weights smoothly?"),
            ],
        ),
        _topic(
            "Data Leakage & Feature Engineering",
            [
                _q("definition", "What is data leakage in machine learning?"),
                _q("conceptual", "Why must you split train and test sets before scaling or imputing features?"),
            ],
            [
                _q("practical", "How do you encode high-cardinality categorical features safely?"),
                _q("scenario", "How would you split a time-series dataset for validation to prevent future leakage?"),
            ],
            [
                _q("scenario", "A churn model looks incredible offline but fails completely in production. What forms of leakage would you audit?"),
                _q("practical", "How do you monitor feature drift and concept drift after deployment?"),
            ],
        ),
        _topic(
            "Deep Learning & Production ML",
            [
                _q("conceptual", "What is transfer learning, and when is it preferred over training from scratch?"),
                _q("definition", "What is the difference between supervised, unsupervised, and reinforcement learning?"),
            ],
            [
                _q("practical", "How do you handle class imbalance using weighting, resampling, or threshold tuning?"),
                _q("technical", "Why are activation functions like ReLU essential in neural networks?"),
            ],
            [
                _q("scenario", "Your inference service has a strict 50 ms latency budget. How would you optimize a heavy ML model for serving?"),
                _q("technical", "How would you safely roll out a new model version using shadow deployment or A/B testing?"),
            ],
        ),
    ],

    "python": [
        _topic(
            "GIL & Concurrency",
            [
                _q("definition", "What is Python's Global Interpreter Lock (GIL)?"),
                _q("conceptual", "When should you use threading versus multiprocessing in Python?"),
            ],
            [
                _q("technical", "How does asyncio handle high-concurrency I/O on a single thread?"),
                _q("practical", "Why do C-extension libraries like NumPy still achieve high parallel speed despite the GIL?"),
            ],
            [
                _q("scenario", "A FastAPI endpoint occasionally freezes all other requests under load. What blocking mistake causes this and how do you fix it?"),
                _q("technical", "How do you combine CPU-bound processing with async web handlers safely?"),
            ],
        ),
        _topic(
            "Memory & Internals",
            [
                _q("definition", "What is the difference between a shallow copy and a deep copy in Python?"),
                _q("conceptual", "Explain mutable versus immutable types in Python with examples."),
            ],
            [
                _q("technical", "How does CPython combine reference counting with cyclic garbage collection?"),
                _q("practical", "Why are mutable default function arguments a classic bug in Python?"),
            ],
            [
                _q("scenario", "A long-running Python worker steadily consumes more RAM until killed. How would you profile and isolate the leak?"),
                _q("technical", "How does Python's dictionary preserve insertion order and maintain fast lookups?"),
            ],
        ),
        _topic(
            "Generators, Decorators & Idioms",
            [
                _q("definition", "What is the difference between a list comprehension and a generator expression?"),
                _q("conceptual", "What is a decorator in Python, and what problem does it solve?"),
            ],
            [
                _q("practical", "Why should decorators use functools.wraps?"),
                _q("technical", "How do context managers (the with statement) guarantee resource cleanup?"),
            ],
            [
                _q("problem_solving", "How would you process a 20 GB log file in Python using constant memory?"),
                _q("practical", "How would you write a parameterized retry decorator with exponential backoff?"),
            ],
        ),
    ],

    "java": [
        _topic(
            "JVM & Memory Model",
            [
                _q("definition", "What is the difference between Stack memory and Heap memory in Java?"),
                _q("conceptual", "Explain the roles of JDK, JRE, and JVM."),
            ],
            [
                _q("technical", "How do generational garbage collectors (Young/Old gen) work in the JVM?"),
                _q("conceptual", "Why is String immutable in Java, and how does the String pool help?"),
            ],
            [
                _q("scenario", "A Java microservice suffers frequent stop-the-world GC pauses. How would you analyze and tune it?"),
                _q("technical", "Explain how happens-before and the volatile keyword prevent visibility bugs."),
            ],
        ),
        _topic(
            "Collections & OOP",
            [
                _q("definition", "What is the difference between String, StringBuilder, and StringBuffer?"),
                _q("conceptual", "Compare Abstract Classes and Interfaces in Java 8+."),
            ],
            [
                _q("technical", "How does HashMap handle hash collisions in Java 8 and later?"),
                _q("practical", "Why must you override hashCode() whenever you override equals()?"),
            ],
            [
                _q("scenario", "Two threads mutate a shared HashMap concurrently and corrupt lookups. How would you fix it safely?"),
                _q("technical", "Explain the difference between intermediate and terminal operations in Java Streams."),
            ],
        ),
    ],

    "javascript": [
        _topic(
            "Event Loop & Async",
            [
                _q("conceptual", "How does the JavaScript event loop handle a resolved Promise and a setTimeout scheduled in the same turn?"),
                _q("definition", "What is the difference between async/await and raw Promise chaining?"),
            ],
            [
                _q("technical", "Explain the difference between the microtask queue and macrotask queue."),
                _q("problem_solving", "Compare Promise.all, Promise.allSettled, and Promise.race."),
            ],
            [
                _q("scenario", "An unhandled promise rejection silently breaks background syncing in your app. How do you enforce proper error handling?"),
                _q("technical", "How would you implement a simple debounce helper function from scratch?"),
            ],
        ),
        _topic(
            "Scope, Closures & Prototypes",
            [
                _q("definition", "What is a closure in JavaScript, and give one practical use case."),
                _q("conceptual", "What is the difference between var, let, and const?"),
            ],
            [
                _q("technical", "How does the 'this' keyword behave differently in arrow functions versus regular functions?"),
                _q("conceptual", "Explain prototypal inheritance in JavaScript."),
            ],
            [
                _q("problem_solving", "Explain why a loop with var and setTimeout logs the final index and how to fix it."),
                _q("technical", "Compare ES modules and CommonJS in terms of loading and tree-shaking."),
            ],
        ),
    ],

    "devops": [
        _topic(
            "Containers & Orchestration",
            [
                _q("definition", "What is the difference between a Docker container and a virtual machine?"),
                _q("conceptual", "What problem does Kubernetes solve when running containerized apps?"),
            ],
            [
                _q("practical", "How do you shrink Docker image sizes and speed up builds using multi-stage Dockerfiles?"),
                _q("technical", "Walk through the lifecycle of a Kubernetes Pod and readiness vs liveness probes."),
            ],
            [
                _q("scenario", "A Kubernetes pod keeps restarting with CrashLoopBackOff right after deployment. How do you diagnose it?"),
                _q("technical", "How does a rolling update avoid dropping active HTTP connections?"),
            ],
        ),
        _topic(
            "CI/CD & Deployment Strategies",
            [
                _q("definition", "What are the core stages of a CI/CD pipeline?"),
                _q("conceptual", "Compare blue-green deployment and canary releases."),
            ],
            [
                _q("practical", "How do you manage secrets and API credentials safely inside CI/CD workflows?"),
                _q("conceptual", "What is Infrastructure as Code (IaC), and how does Terraform detect drift?"),
            ],
            [
                _q("scenario", "A deployment succeeds but latency triples for 10% of users. How would you detect and roll back automatically?"),
                _q("practical", "How do you design idempotent deployment pipelines across staging and production?"),
            ],
        ),
    ],

    "banking_fintech": [
        _topic(
            "Financial Integrity & ACID",
            [
                _q("definition", "Why are ACID properties strictly required in financial transaction systems?"),
                _q("conceptual", "What is a race condition during concurrent bank transfers?"),
            ],
            [
                _q("practical", "How would you design an idempotent payment API to survive network retries?"),
                _q("technical", "Explain double-entry bookkeeping and how it prevents silent balance drift."),
            ],
            [
                _q("scenario", "Debit succeeds on Bank A's service but credit times out on Bank B. How do you reconcile safely?"),
                _q("technical", "Compare Saga patterns and Two-Phase Commit in distributed financial workflows."),
            ],
        ),
        _topic(
            "Security & Encryption",
            [
                _q("definition", "What is the difference between symmetric and asymmetric encryption?"),
                _q("conceptual", "How does TLS/HTTPS protect sensitive banking traffic?"),
            ],
            [
                _q("practical", "How do you protect audit logs and PII data both in transit and at rest?"),
                _q("technical", "How do token rotation and least-privilege access reduce insider risk?"),
            ],
            [
                _q("scenario", "Monitoring detects sudden high-frequency transfers from valid user sessions. What real-time controls would you trigger?"),
                _q("technical", "How do database replication and failover protect zero-data-loss banking SLAs?"),
            ],
        ),
    ],

    "product_manager": [
        _topic(
            "Prioritization & Strategy",
            [
                _q("conceptual", "What evidence would you use to prioritize competing customer feature requests?"),
                _q("definition", "What is the difference between outputs and outcomes on a product roadmap?"),
            ],
            [
                _q("practical", "Compare RICE and MoSCoW prioritization frameworks and when each fits best."),
                _q("scenario", "Sales demands a custom feature for one big client that delays a core launch. How do you decide?"),
            ],
            [
                _q("scenario", "Engineering estimates a flagship feature will take twice as long as expected. How do you rescope without losing user value?"),
                _q("practical", "How do you validate a risky product hypothesis before committing full engineering capacity?"),
            ],
        ),
        _topic(
            "Metrics & Execution",
            [
                _q("definition", "What is a North Star metric, and how do guardrail metrics balance it?"),
                _q("conceptual", "How do you decide whether a product launch was successful?"),
            ],
            [
                _q("practical", "Sign-ups rose 25% but 7-day retention dropped 10%. What would you investigate first?"),
                _q("scenario", "Design an A/B test to measure whether a simplified onboarding flow improves activation."),
            ],
            [
                _q("scenario", "Two leadership stakeholders disagree on quarterly KPIs. How do you drive alignment?"),
                _q("practical", "How do you balance paying down technical debt against shipping visible user features?"),
            ],
        ),
    ],

    "hr": [
        _topic("Career goals", [
            _q("conceptual", "What draws you to this role, and how does it fit your long-term career goals?"),
            _q("conceptual", "What motivates you when a project becomes challenging or ambiguous?"),
        ], [
            _q("conceptual", "Which skill would you most like to develop in this role over the next year, and why?"),
            _q("conceptual", "What would you hope to achieve in your first three months on this team?"),
        ], [
            _q("conceptual", "Where do you see yourself professionally in three to five years?"),
            _q("conceptual", "What would make you want to stay and grow long-term with a company?"),
        ]),
        _topic("Strengths and weaknesses", [
            _q("conceptual", "What is one professional strength you rely on most, and one area you are actively improving?"),
            _q("conceptual", "What accomplishment from the past year are you most proud of?"),
        ], [
            _q("conceptual", "How do you prefer to receive constructive feedback from a manager?"),
            _q("conceptual", "What kind of feedback surprised you in the past and changed how you work?"),
        ], [
            _q("conceptual", "What lesson from a past failure still shapes how you approach work today?"),
            _q("conceptual", "What blind spot have you worked hardest to address in your career?"),
        ]),
        _topic("Teamwork", [
            _q("conceptual", "What kind of team environment helps you do your best work?"),
            _q("scenario", "How do you make sure quieter teammates are heard in a group discussion?"),
        ], [
            _q("conceptual", "How do you adapt your communication style when working with non-technical colleagues?"),
            _q("scenario", "Describe how you contribute to a shared team goal when roles are still forming."),
        ], [
            _q("conceptual", "How do you build alignment across cross-functional partners with different goals?"),
            _q("scenario", "How do you sustain morale and trust across a distributed team?"),
        ]),
        _topic("Time management", [
            _q("practical", "How do you organize your day when juggling multiple tasks and deadlines?"),
        ], [
            _q("scenario", "How do you manage competing expectations when multiple stakeholders need help at once?"),
        ], [
            _q("scenario", "How do you protect deep-focus work while staying responsive to urgent requests?"),
        ]),
        _topic("Adaptability", [
            _q("conceptual", "How do you respond when project requirements change suddenly?"),
        ], [
            _q("scenario", "Tell me about a time you adjusted to an unfamiliar environment or new way of working."),
        ], [
            _q("scenario", "How do you stay effective when goals remain ambiguous for several weeks?"),
        ]),
        _topic("Technical learning", [
            _q("conceptual", "How do you keep your skills up to date as tools and expectations evolve?"),
        ], [
            _q("practical", "Walk me through the most recent tool or concept you taught yourself."),
        ], [
            _q("scenario", "How do you quickly ramp up in an unfamiliar codebase or domain with minimal documentation?"),
        ]),
        _topic("Handling pressure", [
            _q("conceptual", "How do you stay calm and focused during high-pressure deadlines?"),
        ], [
            _q("scenario", "Describe how you handled a stressful week without sacrificing quality."),
        ], [
            _q("scenario", "What do you do when an urgent crisis threatens a major release?"),
        ]),
        _topic("Decision-making", [
            _q("conceptual", "How do you make a decision when you do not have all the facts you want?"),
        ], [
            _q("scenario", "Describe a tough choice where you had to weigh speed against quality."),
        ], [
            _q("scenario", "What framework do you use to evaluate risky trade-offs before committing?"),
        ]),
        _topic("Leadership", [
            _q("conceptual", "What does effective leadership look like to you, even without a formal title?"),
        ], [
            _q("scenario", "How have you helped mentor or unblock a teammate who was stuck?"),
        ], [
            _q("scenario", "How do you earn buy-in for an idea across skeptical stakeholders?"),
        ]),
        _topic("Conflict resolution", [
            _q("scenario", "How do you handle a disagreement with a teammate so the working relationship stays healthy?"),
        ], [
            _q("scenario", "What do you do when you disagree with a team decision that has already been approved?"),
        ], [
            _q("scenario", "How do you mediate when two stakeholders hold strongly opposing views?"),
        ]),
        _topic("Creativity", [
            _q("conceptual", "When did you find an unconventional way to simplify a repetitive task?"),
        ], [
            _q("scenario", "Describe a novel idea you proposed that improved a process or product."),
        ], [
            _q("scenario", "How do you generate fresh ideas when the standard solution hits a wall?"),
        ]),
        _topic("Problem-solving", [
            _q("conceptual", "Walk through the steps you take when facing a problem you have never seen before."),
        ], [
            _q("scenario", "Describe a time you proactively spotted and fixed a hidden issue before launch."),
        ], [
            _q("scenario", "How do you break down a large, complex problem into actionable milestones?"),
        ]),
    ],

    "behavioral": [
        _topic("Conflict resolution", [
            _q("scenario", "Tell me about a time you resolved a disagreement with a teammate. What did you do and what was the outcome?"),
        ], [
            _q("scenario", "Describe a situation where you and a coworker held opposing views on a solution. How did you reach common ground?"),
        ], [
            _q("scenario", "Tell me about a high-stakes dispute with a stakeholder where you had to balance speed and quality."),
        ]),
        _topic("Problem-solving", [
            _q("scenario", "Describe a challenging problem you encountered on a project. How did you diagnose the root cause and fix it?"),
        ], [
            _q("scenario", "Tell me about a time you solved a complex bug or obstacle with limited guidance."),
        ], [
            _q("scenario", "Describe a time you proactively identified and prevented a major problem before it escalated."),
        ]),
        _topic("Adaptability", [
            _q("scenario", "Tell me about a time project requirements changed unexpectedly. How did you adjust your plan?"),
        ], [
            _q("scenario", "Describe a situation where you had to pivot mid-project due to new constraints or feedback."),
        ], [
            _q("scenario", "Tell me about a time you delivered results in an ambiguous situation with no clear playbook."),
        ]),
        _topic("Time management", [
            _q("scenario", "Describe a time you had to juggle multiple competing deadlines. How did you prioritize your work?"),
        ], [
            _q("scenario", "Tell me about a time you had to say no or push back on a request to protect an important deadline."),
        ], [
            _q("scenario", "Describe how you reorganized a project schedule when an unexpected delay hit a critical path."),
        ]),
        _topic("Leadership", [
            _q("scenario", "Tell me about a time you took initiative to lead a task or project without being asked."),
        ], [
            _q("scenario", "Describe a time you mentored or unblocked a colleague so the whole team succeeded."),
        ], [
            _q("scenario", "Tell me about a time you influenced a team direction without holding formal authority."),
        ]),
        _topic("Decision-making", [
            _q("scenario", "Describe a difficult decision you had to make with incomplete information. How did you weigh the options?"),
        ], [
            _q("scenario", "Tell me about a judgment call where you traded off short-term speed for long-term reliability."),
        ], [
            _q("scenario", "Describe a risky decision you made, how you mitigated the downside, and what happened."),
        ]),
        _topic("Technical learning", [
            _q("scenario", "Tell me about a time you had to learn an unfamiliar tool or technology quickly to complete a task."),
        ], [
            _q("scenario", "Describe how you ramped up on a challenging technical concept and applied it on a real project."),
        ], [
            _q("scenario", "Tell me about a time a new technical skill you picked up changed how your team worked."),
        ]),
        _topic("Teamwork", [
            _q("scenario", "Tell me about a time you collaborated across roles to reach a shared goal."),
        ], [
            _q("scenario", "Describe a situation where you supported a teammate who was falling behind."),
        ], [
            _q("scenario", "Tell me about a cross-functional project where effective coordination made the difference."),
        ]),
        _topic("Creativity", [
            _q("scenario", "Tell me about a time you proposed an unconventional or creative solution to an ordinary problem."),
        ], [
            _q("scenario", "Describe a novel idea you introduced that saved effort or improved user experience."),
        ], [
            _q("scenario", "Tell me about a time constraints forced you to invent a clever workaround."),
        ]),
        _topic("Handling pressure", [
            _q("scenario", "Tell me about a time you stayed calm and delivered under intense time pressure."),
        ], [
            _q("scenario", "Describe how you handled an urgent production issue or last-minute crisis."),
        ], [
            _q("scenario", "Tell me about a high-stakes milestone where everything felt overwhelming and how you executed."),
        ]),
        _topic("Career goals", [
            _q("conceptual", "Tell me about a project that clarified what direction you want your career to grow in."),
        ], [
            _q("conceptual", "What kind of impact do you hope to make in your first year in this role?"),
        ], [
            _q("conceptual", "How does this role connect to where you want to be in three to five years?"),
        ]),
        _topic("Strengths and weaknesses", [
            _q("scenario", "Tell me about a mistake you made at work, how you took ownership, and what you learned."),
        ], [
            _q("scenario", "Describe a time critical feedback helped you improve a key weakness."),
        ], [
            _q("scenario", "Tell me about an accomplishment you are most proud of and the personal strengths behind it."),
        ]),
    ],
}

# Company tracks reuse core CS/engineering topics with company-authentic ordering.
_COMPANY_ALIASES: Dict[str, List[str]] = {
    "tcs": ["Object-Oriented Programming", "Databases & SQL", "Stack & Queue", "Arrays & Linked Lists", "Searching & Sorting", "Operating Systems", "Hashing"],
    "wipro": ["Object-Oriented Programming", "Stack & Queue", "Databases & SQL", "Searching & Sorting", "Arrays & Linked Lists", "Operating Systems"],
    "infosys": ["Searching & Sorting", "Databases & SQL", "Object-Oriented Programming", "Recursion & Dynamic Programming", "Hashing", "Arrays & Linked Lists"],
    "capgemini": ["Object-Oriented Programming", "Databases & SQL", "Arrays & Linked Lists", "Stack & Queue", "Hashing", "Computer Networks"],
    "accenture": ["System Design", "Databases & SQL", "Object-Oriented Programming", "Computer Networks", "Operating Systems", "Hashing"],
    "cognizant": ["Databases & SQL", "Operating Systems", "Trees & Graphs", "Stack & Queue", "Object-Oriented Programming", "Searching & Sorting"],
}


def _has_word(text: str, *patterns: str) -> bool:
    return any(re.search(p, text, re.I) for p in patterns)


def get_syllabus_key(role: str, interview_type: str, company_domain: Optional[str] = None) -> str:
    """Resolve the best matching syllabus key using whole-word checks."""
    if interview_type == "HR":
        return "hr"
    if interview_type == "Behavioral":
        return "behavioral"

    domain = (company_domain or "").strip().lower()
    role_text = (role or "").strip().lower()
    is_analyst = _has_word(role_text, r"\bdata analyst\b", r"\banalytics\b", r"\bbi analyst\b", r"\bbusiness intelligence\b")

    if "tcs" in domain and is_analyst:
        return "tcs_data_analyst"
    if is_analyst:
        return "data_analyst"
    if _has_word(domain, r"\bbanking\b", r"\bfintech\b"):
        return "banking_fintech"
    if _has_word(domain, r"\bdevops\b", r"\bcloud\b"):
        return "devops"
    if _has_word(domain, r"\bmachine learning\b", r"\bml\b", r"\bai\b"):
        return "data_science"
    if _has_word(domain, r"\bjavascript\b", r"\bnode\.?js\b"):
        return "javascript"
    if _has_word(domain, r"\bjava\b") and not _has_word(domain, r"\bjavascript\b"):
        return "java"
    if _has_word(domain, r"\bpython\b"):
        return "python"
    if _has_word(domain, r"\bweb\b", r"\bfrontend\b", r"\breact\b"):
        return "frontend"
    if _has_word(domain, r"\bdbms\b", r"\bdatabase\b", r"\bsql\b"):
        return "backend"
    if _has_word(domain, r"\bproduct manager\b", r"\bproduct\b"):
        return "product_manager"
    if _has_word(domain, r"\bdsa\b", r"\balgorithm", r"\boperating system\b", r"\boop\b", r"\bobject\b"):
        return "software_engineer"

    # Match by role when no overriding domain was provided
    if _has_word(role_text, r"\breact\b", r"\bfrontend\b", r"\bui\b"):
        return "frontend"
    if _has_word(role_text, r"\bfull[ -]?stack\b"):
        return "full_stack"
    if _has_word(role_text, r"\bbackend\b", r"\bapi\b", r"\bdatabase\b", r"\bdba\b"):
        return "backend"
    if _has_word(role_text, r"\bdata scientist\b", r"\bmachine learning\b", r"\bml engineer\b", r"\bai engineer\b"):
        return "data_science"
    if _has_word(role_text, r"\bdevops\b", r"\bsre\b", r"\bcloud\b"):
        return "devops"
    if _has_word(role_text, r"\bproduct manager\b"):
        return "product_manager"
    if _has_word(role_text, r"\bpython\b"):
        return "python"
    if _has_word(role_text, r"\bjavascript\b", r"\btypescript\b", r"\bnode\.?js\b"):
        return "javascript"
    if _has_word(role_text, r"\bjava\b") and not _has_word(role_text, r"\bjavascript\b"):
        return "java"
    return "software_engineer"


def get_syllabus(role: str, interview_type: str, company_domain: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return ordered syllabus topic entries tailored to role, format, and domain."""
    domain = (company_domain or "").strip().lower()
    key = get_syllabus_key(role, interview_type, company_domain)
    entries = list(DOMAIN_SYLLABUS.get(key, DOMAIN_SYLLABUS["software_engineer"]))

    # Domain-specific prioritization inside Software Engineer track
    if key == "software_engineer":
        if _has_word(domain, r"\bdbms\b", r"\bdatabase\b", r"\bsql\b"):
            preferred = ["Databases & SQL", "System Design", "Hashing"]
        elif _has_word(domain, r"\boperating system\b", r"\bos\b"):
            preferred = ["Operating Systems", "Computer Networks", "Arrays & Linked Lists"]
        elif _has_word(domain, r"\boop\b", r"\bobject\b"):
            preferred = ["Object-Oriented Programming", "System Design", "Stack & Queue"]
        elif _has_word(domain, r"\bdsa\b", r"\balgorithm"):
            preferred = ["Stack & Queue", "Arrays & Linked Lists", "Hashing", "Searching & Sorting", "Trees & Graphs", "Recursion & Dynamic Programming"]
        else:
            preferred = next((order for comp, order in _COMPANY_ALIASES.items() if comp in domain), [])
        if preferred:
            by_name = {e["topic"]: e for e in entries}
            ordered = [by_name[name] for name in preferred if name in by_name]
            ordered += [e for e in entries if e["topic"] not in preferred]
            entries = ordered

    return entries


# ── Deduplication & Similarity Helpers ───────────────────────────────────────

def _tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9_+#]+", (text or "").lower())
    return {w for w in words if len(w) > 1 and w not in _STOP_WORDS}


def is_similar_question(candidate: str, asked_questions: Sequence[str], threshold: float = 0.72) -> bool:
    """Detect exact or closely rephrased duplicate questions."""
    cand_norm = re.sub(r"\s+", " ", (candidate or "").strip().lower()).strip("?.!\"'")
    if not cand_norm:
        return True
    cand_tokens = _tokens(cand_norm)
    for prev in asked_questions:
        prev_norm = re.sub(r"\s+", " ", (prev or "").strip().lower()).strip("?.!\"'")
        if not prev_norm:
            continue
        if cand_norm == prev_norm:
            return True
        if SequenceMatcher(None, cand_norm, prev_norm).ratio() >= 0.80:
            return True
        prev_tokens = _tokens(prev_norm)
        if cand_tokens and prev_tokens:
            overlap = len(cand_tokens & prev_tokens) / max(1, min(len(cand_tokens), len(prev_tokens)))
            jaccard = len(cand_tokens & prev_tokens) / max(1, len(cand_tokens | prev_tokens))
            if jaccard >= threshold or (len(cand_tokens) >= 4 and len(prev_tokens) >= 4 and overlap >= 0.85):
                return True
    return False


# ── Semi-Adaptive Selection & Budget Helpers ─────────────────────────────────

def choose_followup_budget(topic_number: int = 1, role: str = "") -> int:
    """
    Pick a realistic follow-up limit (1 or 2) for a main topic.
    Alternates naturally so topics get 1 or 2 follow-ups — NEVER unlimited.
    """
    # Deterministic pattern across topics (e.g., 2, 1, 2, 1, 2...) shifted subtly by role
    offset = sum(ord(c) for c in (role or "")) % 2
    budget = 2 if (topic_number + offset) % 2 == 1 else 1
    return max(1, min(MAX_FOLLOWUPS_PER_TOPIC, budget))


def pick_preferred_style(used_styles: Optional[Sequence[str]] = None, turn_index: int = 0) -> str:
    """Pick the least-recently-used question style to ensure variety."""
    counts = {style: 0 for style in QUESTION_STYLES}
    for s in (used_styles or []):
        if s in counts:
            counts[s] += 1
    # Rotate starting offset so interviews don't always open styles in identical order
    rotated = list(QUESTION_STYLES[turn_index % len(QUESTION_STYLES):]) + list(QUESTION_STYLES[:turn_index % len(QUESTION_STYLES)])
    return min(rotated, key=lambda s: counts[s])


def _topic_matches(topic_name: str, seen_topics: Sequence[str]) -> bool:
    t_low = topic_name.strip().lower()
    t_tokens = _tokens(t_low)
    for seen in seen_topics:
        s_low = (seen or "").strip().lower()
        if not s_low:
            continue
        if t_low == s_low or t_low in s_low or s_low in t_low:
            return True
        s_tokens = _tokens(s_low)
        if t_tokens and s_tokens and len(t_tokens & s_tokens) / max(1, min(len(t_tokens), len(s_tokens))) >= 0.75:
            return True
    return False


def _difficulty_order(difficulty: str) -> List[str]:
    if difficulty == "easy":
        return ["easy", "medium", "hard"]
    if difficulty == "hard":
        return ["hard", "medium", "easy"]
    return ["medium", "easy", "hard"]


def pick_next_topic_question(
    role: str,
    interview_type: str,
    company_domain: Optional[str],
    current_topic: str,
    covered_main_topics: Sequence[str],
    asked_questions: Sequence[str],
    difficulty: str = "medium",
    used_styles: Optional[Sequence[str]] = None,
    resume_context: Optional[Dict[str, Any]] = None,
    question_number: int = 2,
    current_competency: Optional[str] = None,
    competencies_covered: Optional[Sequence[str]] = None,
) -> Dict[str, str]:
    """
    Pick an independent, unasked question from a DIFFERENT topic/competency within the same domain.
    Prioritizes completely unexplored competencies and avoids overlapping clusters consecutively
    (e.g., after Conflict resolution, chooses Problem-solving/Adaptability/Time management instead of Teamwork).
    For Resume-Based interviews, uncovered resume projects/skills are rotated first.
    Returns: {"topic", "competency", "question", "style", "source"}
    """
    from app.ai.competency_tracker import competencies_overlap, identify_competency, is_competency_covered

    preferred_style = pick_preferred_style(used_styles, turn_index=question_number)
    seen = list(covered_main_topics or [])
    if current_topic and current_topic not in seen:
        seen.append(current_topic)

    seen_competencies = list(competencies_covered or [])
    if current_competency and current_competency not in seen_competencies:
        seen_competencies.append(current_competency)

    # 1. Resume-Based rotation: cover different resume projects/skills before general syllabus
    if interview_type == "Resume-Based" and isinstance(resume_context, dict):
        projects = [
            p for p in (resume_context.get("projects") or [])
            if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"].strip()
        ]
        for proj in projects:
            p_name = proj["name"].strip()
            if _topic_matches(p_name, seen):
                continue
            techs = [str(t).strip() for t in (proj.get("technologies") or []) if str(t).strip()][:2]
            tech_clause = f" with {', '.join(techs)}" if techs else ""
            candidate = f"Switching to another project on your resume: what was the hardest technical decision you made in {p_name}{tech_clause}?"
            if not is_similar_question(candidate, asked_questions):
                return {"topic": p_name, "competency": p_name, "question": candidate, "style": "practical", "source": "resume"}

        skills_dict = resume_context.get("skills") if isinstance(resume_context.get("skills"), dict) else {}
        skills = [str(s).strip() for s in (skills_dict.get("all_skills") or []) if str(s).strip()]
        for skill in skills:
            if _topic_matches(skill, seen):
                continue
            candidate = f"Moving to a different skill listed on your resume: how have you applied {skill} in a real project, and what trade-offs did you face?"
            if not is_similar_question(candidate, asked_questions):
                return {"topic": skill, "competency": skill, "question": candidate, "style": "practical", "source": "resume"}

    # 2. Domain/Role Syllabus selection (strictly avoiding covered & overlapping competencies)
    syllabus = get_syllabus(role, interview_type, company_domain)
    diff_order = _difficulty_order(difficulty)

    def _find_in_entries(entries: Sequence[Dict[str, Any]], require_preferred_style: bool) -> Optional[Dict[str, str]]:
        for entry in entries:
            topic_name = entry["topic"]
            for diff in diff_order:
                for q in entry["questions"].get(diff, []):
                    if require_preferred_style and q["style"] != preferred_style:
                        continue
                    if not is_similar_question(q["text"], asked_questions):
                        comp = identify_competency(q["text"], interview_type=interview_type, topic_hint=topic_name)
                        return {"topic": topic_name, "competency": comp, "question": q["text"], "style": q["style"], "source": "syllabus"}
        return None

    uncovered_topics = [
        e for e in syllabus
        if not _topic_matches(e["topic"], seen)
        and not is_competency_covered(e["topic"], seen_competencies, check_cluster=False)
    ]
    # Prefer competencies outside the immediately previous overlapping cluster (e.g. avoid Conflict -> Teamwork)
    orthogonal_uncovered = [
        e for e in uncovered_topics
        if not (current_competency and competencies_overlap(e["topic"], current_competency))
    ]

    # Pass A: Uncovered orthogonal competency matching preferred style
    found = _find_in_entries(orthogonal_uncovered, require_preferred_style=True)
    if found:
        return found

    # Pass B: Any uncovered orthogonal competency
    found = _find_in_entries(orthogonal_uncovered, require_preferred_style=False)
    if found:
        return found

    # Pass C: Any uncovered topic (even if related cluster remains as last uncovered)
    found = _find_in_entries(uncovered_topics, require_preferred_style=False)
    if found:
        return found

    # Pass D: If all syllabus topics have been covered, pick any topic != current_competency & non-overlapping
    other_topics = [
        e for e in syllabus
        if not _topic_matches(e["topic"], [current_topic])
        and not (current_competency and competencies_overlap(e["topic"], current_competency))
    ]
    found = _find_in_entries(other_topics, require_preferred_style=False)
    if found:
        return found

    # Pass E: Any unasked question anywhere in syllabus
    found = _find_in_entries(syllabus, require_preferred_style=False)
    if found:
        return found

    # Final fallback: role-aware independent question
    return {
        "topic": f"{role} Problem Solving",
        "competency": "Problem-solving" if interview_type in ("HR", "Behavioral") else f"{role} Problem Solving",
        "question": f"Switching topics: describe a practical trade-off you expect to handle regularly as a {role}.",
        "style": preferred_style,
        "source": "fallback",
    }


def list_uncovered_topics(
    role: str,
    interview_type: str,
    company_domain: Optional[str],
    covered_main_topics: Sequence[str],
    current_topic: str,
) -> List[str]:
    """Return names of syllabus topics not yet asked in this session."""
    seen = list(covered_main_topics or [])
    if current_topic and current_topic not in seen:
        seen.append(current_topic)
    syllabus = get_syllabus(role, interview_type, company_domain)
    return [e["topic"] for e in syllabus if not _topic_matches(e["topic"], seen)]


def should_force_topic_switch(
    followup_count: int,
    max_followups_for_topic: int,
    candidate_behavior: Optional[str] = None,
    final_score: Optional[int] = None,
    estimated: bool = False,
) -> Tuple[bool, str]:
    """
    Decide whether the next question MUST switch to a brand-new topic.
    Enforces the hard cap of MAX_FOLLOWUPS_PER_TOPIC (2) follow-ups.
    """
    effective_cap = max(1, min(MAX_FOLLOWUPS_PER_TOPIC, int(max_followups_for_topic or MAX_FOLLOWUPS_PER_TOPIC)))

    if followup_count >= MAX_FOLLOWUPS_PER_TOPIC:
        return True, "max_followups_reached"

    # If the candidate struggled/didn't know and we already asked 1 clarification follow-up, move on.
    if followup_count >= 1 and (
        candidate_behavior == "dont_know"
        or (not estimated and final_score is not None and final_score < 45)
    ):
        return True, "move_on_after_clarification"

    if followup_count >= effective_cap:
        return True, "topic_budget_complete"

    return False, "follow_up_allowed"
