/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * File Name          : freertos.c
  * Description        : Code for freertos applications
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */

/* Includes ------------------------------------------------------------------*/
#include "FreeRTOS.h"
#include "task.h"
#include "main.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include "faults.h"
#include "idle_power.h"

/* This hook relies on the 1 kHz tick to bound WFI wakeups. Enabling tickless
 * idle without replacing the wake/timebase contract would remove that bound. */
#if (configUSE_TICKLESS_IDLE != 0)
#error "SFW-01.8 shallow Sleep requires a running tick; re-evaluate tickless idle first."
#endif
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */

/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */

/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/
/* USER CODE BEGIN Variables */
/* Anti-recursion latch for vApplicationMallocFailedHook(): with the heap
exhausted, a second failure while handling the first must reset, not
re-enter. .bss, re-zeroed by startup on the way back up. */
static volatile uint32_t s_malloc_hook_active = 0U;
/* USER CODE END Variables */

/* Private function prototypes -----------------------------------------------*/
/* USER CODE BEGIN FunctionPrototypes */

/* USER CODE END FunctionPrototypes */

/* Hook prototypes */
void vApplicationIdleHook(void);
void vApplicationStackOverflowHook(xTaskHandle xTask, signed char *pcTaskName);
void vApplicationMallocFailedHook(void);

/* USER CODE BEGIN 2 */
static void idle_enter_sleep_wfi(void)
{
   /* SPF V3 §3.6.4 "OBSW Design Description": shallow STM32L4 Sleep only.
      Main regulator and both 1 kHz tick sources stay active; any enabled
      interrupt wakes the CPU and the HAL clears SLEEPDEEP before WFI. */
   HAL_PWR_EnterSLEEPMode(PWR_MAINREGULATOR_ON, PWR_SLEEPENTRY_WFI);
}

void vApplicationIdleHook( void )
{
   /* vApplicationIdleHook() will only be called if configUSE_IDLE_HOOK is set
   to 1 in FreeRTOSConfig.h. It will be called on each iteration of the idle
   task. It is essential that code added to this hook function never attempts
   to block in any way (for example, call xQueueReceive() with a block time
   specified, or call vTaskDelay()). If the application makes use of the
   vTaskDelete() API function (as this demo application does) then it is also
   important that vApplicationIdleHook() is permitted to return to its calling
   function, because it is the responsibility of the idle task to clean up
   memory allocated by the kernel to any task that has since been deleted. */
   (void)idle_power_enter_once(idle_enter_sleep_wfi);
}
/* USER CODE END 2 */

/* USER CODE BEGIN 4 */
void vApplicationStackOverflowHook(xTaskHandle xTask, signed char *pcTaskName)
{
   (void)xTask;
   (void)pcTaskName;
   /* Run time stack overflow checking is performed if
   configCHECK_FOR_STACK_OVERFLOW is defined to 1 or 2. This hook function is
   called if a stack overflow is detected. */
   (void)xTask;

   /* Fault containment (NASA-STD-8739.8): by the time this hook runs the
      offending task has already written past its stack, so the surrounding
      memory can no longer be trusted. Record which task overflowed in the
      LastStates pool and reboot into a known-good state - this call does not
      return. Interrupts are deliberately left enabled so that the HAL Flash
      driver's tick-based timeouts still work while the record is written. */
   fault_log_stack_overflow((const char *)pcTaskName);
}
/* USER CODE END 4 */

/* USER CODE BEGIN 5 */
void vApplicationMallocFailedHook(void)
{
   /* vApplicationMallocFailedHook() will only be called if
   configUSE_MALLOC_FAILED_HOOK is set to 1 in FreeRTOSConfig.h. It is a hook
   function that will get called if a call to pvPortMalloc() fails.
   pvPortMalloc() is called internally by the kernel whenever a task, queue,
   timer or semaphore is created. It is also called by various parts of the
   demo application. If heap_1.c or heap_2.c are used, then the size of the
   heap available to pvPortMalloc() is defined by configTOTAL_HEAP_SIZE in
   FreeRTOSConfig.h, and the xPortGetFreeHeapSize() API function can be used
   to query the size of free heap space that remains (although it does not
   provide information on how the remaining heap might be fragmented). */

   /* Fault containment (NASA-STD-8739.8): a heap exhaustion is never
      silent. With the heap exhausted nothing here may block or allocate,
      so every unsafe context resets immediately and the normal path
      stages the heap watermarks in a reset-persistent slot and reboots
      (fault_malloc_flush() persists the slot to LastStates at task
      level on the next boot). None of the exits below return. */
   if (s_malloc_hook_active != 0U)
   {
      /* Re-entry while handling the first failure: reset, do not recurse. */
      NVIC_SystemReset();
   }
   else
   {
      s_malloc_hook_active = 1U;
      if (__get_IPSR() != 0U)
      {
         /* ISR context: pvPortMalloc() never runs in handler mode, so the
            heap watermarks may be mid-update and no hook contract holds. */
         NVIC_SystemReset();
      }
      else if (xTaskGetSchedulerState() == taskSCHEDULER_SUSPENDED)
      {
         /* Suspended scheduler: a mutex holder could never run to release
            its lock, so even the deferred path is skipped - the reset is
            the containment either way. */
         NVIC_SystemReset();
      }
      else
      {
         fault_log_malloc_failed();
      }
   }
}
/* USER CODE END 5 */

/* Private application code --------------------------------------------------*/
/* USER CODE BEGIN Application */

/* USER CODE END Application */

