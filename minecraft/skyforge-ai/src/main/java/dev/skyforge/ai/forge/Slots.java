package dev.skyforge.ai.forge;

/** The blank suits added to Skyforge's list. Kept apart: it is read while that list is being made. */
public final class Slots {
   public static final int COUNT = 40;

   private Slots() {
   }

   public static String id(int slot) {
      return String.format("forge%02d", slot + 1);
   }
}
