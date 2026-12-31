package dev.skyforge.ai.motion;

import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.BlockPos;
import net.minecraft.util.Mth;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.LightLayer;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.LightBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Fire that lights what is near it in the dark. It puts the game's own invisible light block in the air on this computer only: the server
 * and the saved world never hear of it, and it works with any renderer or shader pack.
 */
final class Lamps {
   private static final class Lamp {
      BlockPos at;
      BlockState was;
      int bright, asked;
      Vec3 from, way;
      float push;
   }

   private static final Map<Integer, Lamp> ALL = new HashMap<>();
   private static ClientLevel in;
   private static int clock, spare;

   private Lamps() {
   }

   /** 0 at midnight, 1 at noon. */
   static float day(ClientLevel level) {
      return Mth.clamp((level.getSkyDarken(1) - 0.2F) / 0.8F, 0, 1);
   }

   /** A jet at {@code from} blowing along {@code way}; it shines from where it strikes, or from itself. */
   static void jet(int who, Vec3 from, Vec3 way, float push) {
      Lamp l = ALL.computeIfAbsent(who, k -> new Lamp());
      l.from = from;
      l.way = way;
      l.push = push;
      l.asked = clock;
   }

   /** A flash that is over in a moment, such as an explosion. */
   static void flash(Vec3 at) {
      Lamp l = new Lamp();
      l.from = at;
      l.push = 1;
      l.asked = clock + 7;
      ALL.put(--spare, l);
   }

   static void clear() {
      ALL.clear();
      in = null;
   }

   private static void off(ClientLevel level, Lamp l) {
      if (l.at != null && level.getBlockState(l.at).is(Blocks.LIGHT)) {
         level.setBlock(l.at, l.was, 18);
      }
      l.at = null;
   }

   static void tick(Minecraft mc) {
      clock++;
      if (in != mc.level) {
         ALL.clear();
         in = mc.level;
      }
      boolean keep = !dev.skyforge.ai.NanoPilot.on();       // it looks at blocks to find its way and to build
      Iterator<Lamp> all = ALL.values().iterator();
      while (all.hasNext()) {
         Lamp l = all.next();
         if (clock - l.asked > 3 || !keep) {
            off(in, l);
            all.remove();
            continue;
         }
         if (clock % 2 != 0 && l.at != null) {
            continue;
         }
         place(mc, l);
      }
   }

   private static void place(Minecraft mc, Lamp l) {
      BlockPos to = null;
      int bright = 0;
      if (l.from.distanceToSqr(mc.player.position()) < 64 * 64) {
         Vec3 spot = l.from;
         float strong = 11 + 4 * l.push;
         if (l.way != null) {
            var hit = in.clip(new ClipContext(l.from, l.from.add(l.way.scale(10)), ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, mc.player));
            if (hit.getType() != HitResult.Type.MISS) {
               double far = hit.getLocation().distanceTo(l.from);
               spot = hit.getLocation().subtract(l.way.scale(Math.min(far, 0.9)));
               strong -= (float)far * 0.6F;
            } else {
               spot = l.from.add(l.way);
            }
         }
         to = free(BlockPos.containing(spot), l.at);
         bright = Mth.clamp(Math.round(strong), 0, 15);
         if (to != null) {
            float sky = in.getBrightness(LightLayer.SKY, to) - (1 - day(in)) * 11;
            if (sky > 9 || bright < 5) {                    // broad daylight: nobody would see it
               to = null;
            }
         }
      }
      if (to == null) {
         off(in, l);
      } else if (!to.equals(l.at) || Math.abs(bright - l.bright) > 1) {
         BlockState was = to.equals(l.at) ? l.was : in.getBlockState(to);
         Lamp old = new Lamp();
         old.at = to.equals(l.at) ? null : l.at;
         old.was = l.was;
         in.setBlock(to, Blocks.LIGHT.defaultBlockState().setValue(LightBlock.LEVEL, bright), 18);
         off(in, old);                                      // the new one first, so it never blinks
         l.at = to;
         l.was = was;
         l.bright = bright;
      }
   }

   /** The nearest block of plain air, or the one this lamp already has; null if there is none. */
   private static BlockPos free(BlockPos p, BlockPos mine) {
      for (BlockPos q : new BlockPos[]{p, p.above(), p.above(2), p.north(), p.south(), p.east(), p.west()}) {
         if (q.equals(mine) || in.getBlockState(q).isAir()) {
            return q;
         }
      }
      return null;
   }
}
