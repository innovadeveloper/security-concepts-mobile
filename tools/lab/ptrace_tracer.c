// Laboratory: attach to a PID with ptrace, keep it running, detach after N seconds.
#include <sys/ptrace.h>
#include <sys/wait.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
int main(int argc, char** argv) {
  if (argc != 3) return 2;
  pid_t pid = atoi(argv[1]); int seconds = atoi(argv[2]), status;
  if (ptrace(PTRACE_ATTACH, pid, 0, 0) != 0) { perror("attach"); return 1; }
  waitpid(pid, &status, __WALL);
  ptrace(PTRACE_CONT, pid, 0, 0);
  printf("attached %d\n", pid); fflush(stdout);
  sleep(seconds);
  kill(pid, SIGSTOP); waitpid(pid, &status, __WALL);
  ptrace(PTRACE_DETACH, pid, 0, 0);
  kill(pid, SIGCONT);
  printf("detached\n");
  return 0;
}
