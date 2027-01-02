package dev.skyforge.ai.heart;

import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Iterator;
import java.util.List;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;
import net.minecraft.world.item.context.UseOnContext;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.SlabBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.SlabType;
import net.minecraft.world.entity.player.Player;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.server.ServerStoppingEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;

/** A whole hall for suits in one box: a dark room with a strip of sky, eleven stands, and the suits fly in when it is up. */
public class HallKit extends Item {
   private static final int HALF = 8, DEEP = 13, HIGH = 6;
   private static final List<Site> SITES = new ArrayList<>();

   private record Put(BlockPos at, BlockState state) {
   }

   private static final class Site {
      ServerLevel level;
      UUID owner;
      final ArrayDeque<Put> left = new ArrayDeque<>();
      final List<BlockPos> stands = new ArrayList<>();
      int total;
   }

   public HallKit(Properties props) {
      super(props);
   }

   static void listen() {
      NeoForge.EVENT_BUS.addListener((ServerTickEvent.Post e) -> tick(e.getServer()));
      NeoForge.EVENT_BUS.addListener((ServerStoppingEvent e) -> {          // never leave half a hall behind
         SITES.forEach(s -> s.left.forEach(k -> s.level.setBlock(k.at, k.state, Block.UPDATE_CLIENTS)));
         SITES.clear();
      });
   }

   @Override
   public void appendHoverText(ItemStack stack, TooltipContext context, List<Component> lines, TooltipFlag flag) {
      lines.add(Component.literal("Use it on the ground: a hall with 11 suit stands goes up"));
      lines.add(Component.literal("Needs clear space: 17 wide, 13 deep, 7 high"));
   }

   @Override
   public InteractionResult useOn(UseOnContext c) {
      if (!(c.getPlayer() instanceof ServerPlayer p) || !(c.getLevel() instanceof ServerLevel level)) {
         return InteractionResult.sidedSuccess(c.getLevel().isClientSide);
      }
      Direction in = c.getHorizontalDirection();                // away from whoever places it
      BlockPos at = c.getClickedPos();
      at = level.getBlockState(at).canBeReplaced() ? at.below() : at;
      BlockPos door = at.relative(in);
      Site site = plan(level, p, door, in);
      if (site == null) {
         PowerSystem.message(p, "Not enough clear space here. The hall needs 17 wide, 13 deep and 7 high in front of you");
         return InteractionResult.FAIL;
      }
      SITES.add(site);
      c.getItemInHand().consume(1, p);
      PowerSystem.sound(p, ModContent.CORE_ON.get(), 1, 0.8F);
      PowerSystem.message(p, "Building the suit hall");
      return InteractionResult.CONSUME;
   }

   private static BlockPos real(BlockPos door, Direction in, int x, int y, int z) {
      return door.relative(in, z).relative(in.getClockWise(), x).above(y);
   }

   private static Site plan(ServerLevel level, Player p, BlockPos door, Direction in) {
      Site s = new Site();
      s.level = level;
      s.owner = p.getUUID();
      Direction right = in.getClockWise(), left = right.getOpposite(), out = in.getOpposite();
      List<Put> all = new ArrayList<>();
      for (int x = -HALF; x <= HALF; x++) {
         for (int z = 0; z < DEEP; z++) {
            for (int y = 1; y <= HIGH + 1; y++) {
               BlockPos at = real(door, in, x, y, z);
               if (!level.isInWorldBounds(at) || !level.isLoaded(at) || !level.getBlockState(at).canBeReplaced() || !level.mayInteract(p, at) || !p.mayUseItemAt(at, Direction.UP, ItemStack.EMPTY)) {
                  return null;
               }
               BlockState want = y > HIGH ? null : block(x, y, z, in);
               if (want != null) {
                  all.add(new Put(at, want));
                  if (want.getBlock() instanceof SuitStand) {
                     s.stands.add(at);
                  }
               } else if (!level.getBlockState(at).isAir()) {
                  all.add(new Put(at, Blocks.AIR.defaultBlockState()));
               }
            }
            for (int y = 0; y > -5; y--) {                     // something to stand on where the ground falls away
               BlockPos at = real(door, in, x, y, z);
               if (!level.isLoaded(at) || !level.getBlockState(at).canBeReplaced()) {
                  break;
               }
               all.add(new Put(at, Blocks.DEEPSLATE_TILES.defaultBlockState()));
            }
         }
      }
      for (int x = -2; x <= 2; x++) {                          // one step up at the door
         BlockPos at = real(door, in, x, 1, -1);
         if (level.isLoaded(at) && level.getBlockState(at).canBeReplaced() && !level.getBlockState(at.below()).canBeReplaced() && level.mayInteract(p, at)) {
            all.add(new Put(at, Blocks.POLISHED_DEEPSLATE_STAIRS.defaultBlockState().setValue(StairBlock.FACING, in)));
         }
      }
      BlockPos middle = real(door, in, 0, 0, 0);
      all.sort(Comparator.<Put>comparingInt(k -> k.at.getY()).thenComparingDouble(k -> k.at.distSqr(middle)));
      s.left.addAll(all);
      s.total = all.size();
      // the middle of the back wall first, then outwards
      BlockPos best = real(door, in, 0, 2, 10);
      s.stands.sort(Comparator.comparingDouble(k -> k.distSqr(best)));
      return s;
   }

   /** What stands at x (the door is at 0), y (1 is the floor) and z (0 is the front wall). Null for air. */
   private static BlockState block(int x, int y, int z, Direction in) {
      int side = Math.abs(x);
      Direction towards = x < 0 ? in.getClockWise() : in.getCounterClockWise();        // from a wall to the middle
      BlockState dark = Blocks.DEEPSLATE_TILES.defaultBlockState(), steel = Blocks.POLISHED_DEEPSLATE.defaultBlockState(), glow = Blocks.SEA_LANTERN.defaultBlockState(),
         panel = Blocks.GRAY_CONCRETE.defaultBlockState(), black = Blocks.POLISHED_BLACKSTONE.defaultBlockState();
      if (y == 1) {
         return side == HALF || z == 0 || z == DEEP - 1 ? dark : side == 2 && z > 0 ? glow : side < 2 ? black : steel;
      }
      boolean outer = side == HALF || z == 0 || z == DEEP - 1;
      if (y == HIGH) {                                         // a strip of sky down the middle, lamps over the stands
         return outer ? dark : side <= 1 && z < DEEP - 2 ? Blocks.GRAY_STAINED_GLASS.defaultBlockState() : side == 6 && z % 2 == 0 && z < 9 || z == 10 && (side == 0 || side == 3) ? glow : panel;
      }
      if (z == 0) {
         return side <= 1 && y <= 4 ? null : side == 2 || side == HALF || side == 5 ? black : side < 2 ? black : Blocks.GRAY_STAINED_GLASS.defaultBlockState();
      }
      if (side == HALF) {                                      // each stand has a niche: pillars between, a lit slit behind
         return z == DEEP - 1 || z % 2 == 1 ? black : z < 9 ? y == 4 ? glow : panel : panel;
      }
      if (z == DEEP - 1) {
         return side == 0 || side == 3 ? y == 5 ? glow : panel : side == 1 || side == 4 || side == 2 ? black : panel;
      }
      BlockState stand = dev.skyforge.ai.gear.Gear.STAND.get().defaultBlockState();
      if (side == 6 && y == 2 && z >= 2 && z <= 8 && z % 2 == 0) {
         return stand.setValue(SuitStand.FACING, towards);
      }
      if (z == 10 && y == 2 && side == 3) {
         return stand.setValue(SuitStand.FACING, in.getOpposite());
      }
      if (side <= 1 && z >= 9 && z <= 11 && y == 2) {          // the dais for the best one
         return z == 9 ? Blocks.POLISHED_DEEPSLATE_STAIRS.defaultBlockState().setValue(StairBlock.FACING, in) : steel;
      }
      if (x == 0 && z == 10 && y == 3) {
         return stand.setValue(SuitStand.FACING, in.getOpposite()).setValue(SuitStand.TURN, true);
      }
      return null;
   }

   private static void tick(MinecraftServer server) {
      for (Iterator<Site> i = SITES.iterator(); i.hasNext(); ) {
         Site s = i.next();
         for (int n = 0; n < 9 && !s.left.isEmpty(); n++) {
            Put k = s.left.poll();
            s.level.setBlock(k.at, k.state, Block.UPDATE_ALL);
            if (n == 0 && !k.state.isAir()) {
               var sound = k.state.getSoundType();
               s.level.playSound(null, k.at, sound.getPlaceSound(), SoundSource.BLOCKS, 0.7F, 0.8F + 0.5F * (s.total - s.left.size()) / s.total);
               s.level.sendParticles(ParticleTypes.ELECTRIC_SPARK, k.at.getX() + 0.5, k.at.getY() + 0.8, k.at.getZ() + 0.5, 4, 0.3, 0.2, 0.3, 0.05);
            }
         }
         if (s.left.isEmpty()) {
            i.remove();
            ServerPlayer p = server.getPlayerList().getPlayer(s.owner);
            if (p != null && p.level() == s.level) {
               int sent = Party.fill(p, s.stands);
               PowerSystem.sound(p, ModContent.CORE_ON.get(), 1, 1.1F);
               PowerSystem.message(p, "The suit hall is ready. " + (sent == 0 ? "Right-click a stand in a suit to put it on show" : sent + (sent == 1 ? " suit is" : " suits are") + " flying in"));
            }
         }
      }
   }
}
