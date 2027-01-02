package dev.skyforge.ai.arms;

/**
 * Which strike comes next. The server and every screen count with the same rule from the same swings, so what is seen and what is done agree without a word between them.
 */
public final class Combo {
   /** How a strike is drawn and what it is worth. Flat, rising, over the top, a thrust; the same two from the left; both at once; the shield; all the way round; down from the air. */
   public enum Cut {
      FLAT(1, 0.15F, 0), RISE(1.1F, 0.1F, 0.42F), OVER(1.25F, 0.2F, 0), THRUST(1.6F, 0.9F, 0), LEFT_FLAT(1, 0.15F, 0), LEFT_RISE(1.1F, 0.1F, 0.38F), CROSS(1.9F, 0.8F, 0.1F), BASH(0.7F, 1.3F, 0.1F), ROUND(2.4F, 1.1F, 0.15F), DIVE(1.6F, 0.35F, 0);

      public final float hurt, push, lift;

      Cut(float hurt, float push, float lift) {
         this.hurt = hurt;
         this.push = push;
         this.lift = lift;
      }
   }

   private static final Cut[] ONE = {Cut.FLAT, Cut.RISE, Cut.OVER, Cut.THRUST}, TWO = {Cut.FLAT, Cut.LEFT_FLAT, Cut.RISE, Cut.LEFT_RISE, Cut.CROSS}, GUARDED = {Cut.FLAT, Cut.BASH, Cut.OVER, Cut.THRUST};
   /** A pause longer than this starts again at the first strike. */
   public static final int GAP = 24, FULL = 20;
   private int step = -1;
   private long last = -1000;

   static Cut[] chain(Gun g) {
      return g == Gun.TWIN ? TWO : g == Gun.WARD ? GUARDED : ONE;
   }

   private int coming(Gun g, long now) {
      return now - last > GAP || now < last ? 0 : (step + 1) % chain(g).length;
   }

   /** What a strike at this moment would be. */
   public Cut peek(Gun g, long now, boolean full, boolean falling, boolean racing) {
      return full ? Cut.ROUND : racing ? Cut.THRUST : falling ? Cut.DIVE : chain(g)[coming(g, now)];
   }

   public Cut swing(Gun g, long now, boolean full, boolean falling, boolean racing) {
      Cut c = peek(g, now, full, falling, racing);
      step = full || racing || falling ? -1 : coming(g, now);              // those stand on their own
      last = now;
      return c;
   }

   /** The one the whole chain was for. */
   public static boolean last(Gun g, Cut c) {
      return c == chain(g)[chain(g).length - 1];
   }
}
