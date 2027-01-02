package dev.skyforge.ai.motion;

import net.minecraft.util.Mth;

/** The four strengths of a blaster shot. */
public final class Charge {
   public static final int[] PERCENT = {50, 75, 100, 200};
   private static final int[] FROM = {0, 7, 15, 30};
   /** A shot's strength travels as the width of its beam. */
   private static final float[] HAND = {0.05F, 0.075F, 0.1F, 0.18F}, CANNON = {0.21F, 0.22F, 0.23F, 0.26F};

   private Charge() {
   }

   public static int level(int ticks) {
      return ticks >= FROM[3] ? 3 : ticks >= FROM[2] ? 2 : ticks >= FROM[1] ? 1 : 0;
   }

   public static float width(int level, boolean cannon) {
      return (cannon ? CANNON : HAND)[level];
   }

   /** Which strength a beam was fired at, or -1 when it isn't a blaster's. */
   static int of(float width) {
      for (int i = 0; i < 4; i++) {
         if (Math.abs(width - HAND[i]) < 1.0E-4F || Math.abs(width - CANNON[i]) < 1.0E-4F) {
            return i;
         }
      }
      return -1;
   }

   /** Whether a beam this wide comes out of a suit's own weapons. */
   public static boolean fired(float width) {
      return of(width) >= 0 || width > 0.034F && width < 0.036F || width > 0.215F && width < 0.225F || width > 0.29F && width < 0.31F;
   }

   /** Where the marks sit on the charging ring, 0 to 1. */
   public static float mark(int level) {
      return Mth.clamp(FROM[level] / 30F, 0, 1);
   }
}
