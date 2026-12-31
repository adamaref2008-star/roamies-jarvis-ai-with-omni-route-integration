package dev.skyforge.ai.mixin;

import dev.skyforge.ai.motion.Flight;
import dev.skyforge.ai.motion.Motion;
import dev.skyforge.client.FlightPose;
import dev.skyforge.net.PosePayload;
import net.minecraft.client.model.PlayerModel;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Overwrite;
import org.spongepowered.asm.mixin.Unique;

/** Swaps the whole flying body for {@link Flight}. Everything that asks for a pose keeps asking in the same place. */
@Mixin(value = FlightPose.class, remap = false)
public abstract class FlightBody {
   @Unique
   private Flight ai$own = new Flight();

   /** @author Suit Link @reason new flight animation */
   @Overwrite
   public void tick(Player p, PosePayload state, boolean braking, float landing) {
      ai$own = Motion.of(p).flight;
      ai$own.tick(p, state, braking, landing);
   }

   /** @author Suit Link @reason new flight animation */
   @Overwrite
   public float tilt(float partial) {
      return ai$own.tilt(partial);
   }

   /** @author Suit Link @reason new flight animation */
   @Overwrite
   public float lean(float partial) {
      return ai$own.lean(partial);
   }

   /** @author Suit Link @reason new flight animation */
   @Overwrite
   public float sink(float partial) {
      return ai$own.sink(partial);
   }

   /** @author Suit Link @reason new flight animation */
   @Overwrite
   public float stretch(float partial) {
      return ai$own.stretch(partial);
   }

   /** @author Suit Link @reason new flight animation */
   @Overwrite
   public void apply(PlayerModel<?> m, LivingEntity e, float partial) {
      // Player Animator has put it on already, through Clips
   }
}
