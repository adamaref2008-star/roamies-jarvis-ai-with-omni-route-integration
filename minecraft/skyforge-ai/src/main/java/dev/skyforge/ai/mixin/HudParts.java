package dev.skyforge.ai.mixin;

import dev.skyforge.client.Hud;
import java.util.List;
import net.minecraft.client.Minecraft;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.phys.Vec3;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;
import org.spongepowered.asm.mixin.gen.Invoker;

/** What the stock display knows, for the one that replaces it. */
@Mixin(value = Hud.class, remap = false)
public interface HudParts {
   @Accessor(value = "hostiles", remap = false)
   static List<Entity> ai$hostiles() {
      throw new AssertionError();
   }

   @Accessor(value = "bootedAt", remap = false)
   static int ai$bootedAt() {
      throw new AssertionError();
   }

   @Accessor(value = "bootedAt", remap = false)
   static void ai$bootedAt(int tick) {
      throw new AssertionError();
   }

   @Invoker(value = "project", remap = false)
   static int[] ai$project(Minecraft mc, Vec3 pos, int w, int h) {
      throw new AssertionError();
   }
}
