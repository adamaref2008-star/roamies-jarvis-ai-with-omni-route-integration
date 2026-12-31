package dev.skyforge.ai.gear;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.FluidTags;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;

/** A blaster shot that goes into water boils a hole in it. The sea closes over it again; a puddle is gone. */
public final class Steam {
   private static final float[] REACH = {1.2F, 1.7F, 2.3F, 3.7F};

   private Steam() {
   }

   /** Where a shot first meets water, or null. Under water it is the end of the shot that boils. */
   public static Vec3 meets(Level level, net.minecraft.world.entity.Entity who, Vec3 from, Vec3 to) {
      if (level.getFluidState(BlockPos.containing(from)).is(FluidTags.WATER)) {
         Vec3 end = to.add(from.subtract(to).normalize().scale(0.4));
         return level.getFluidState(BlockPos.containing(end)).is(FluidTags.WATER) ? end : null;
      }
      var hit = level.clip(new ClipContext(from, to.add(to.subtract(from).normalize().scale(0.1)), ClipContext.Block.COLLIDER, ClipContext.Fluid.ANY, who));
      return hit.getType() != HitResult.Type.MISS && level.getFluidState(hit.getBlockPos()).is(FluidTags.WATER) ? hit.getLocation() : null;
   }

   public static float reach(int strength) {
      return REACH[strength];
   }

   public static void boil(ServerPlayer p, Vec3 from, Vec3 to, int strength) {
      ServerLevel level = p.serverLevel();
      Vec3 at = meets(level, p, from, to);
      if (at == null || p.isSpectator() || !p.mayBuild()) {
         return;
      }
      float r = REACH[strength];
      BlockPos mid = BlockPos.containing(at);
      int n = (int)Math.ceil(r);
      for (BlockPos k : BlockPos.betweenClosed(mid.offset(-n, -n, -n), mid.offset(n, 1, n))) {
         if (k.getCenter().distanceToSqr(at) <= r * r && level.getBlockState(k).is(Blocks.WATER) && level.mayInteract(p, k)) {
            level.setBlockAndUpdate(k.immutable(), Blocks.AIR.defaultBlockState());
         }
      }
   }
}
